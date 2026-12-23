import AppKit
import ApplicationServices
import Carbon.HIToolbox

/// ⌘⇧K anywhere: shorten the selected text with the local Toksnip service and put it back.
///
/// With the Accessibility permission, the shortcut copies the selection, compresses it, pastes the
/// result over it (⌘Z undoes it in most apps) and then restores the clipboard. Without it, macOS does
/// not let an app read another app's selection, so the shortcut compresses whatever is on the
/// clipboard and leaves the result there to paste. Nothing leaves the Mac: the text goes only to the
/// app's own local service.
@MainActor
final class CompressShortcut {
    /// The local service address and session key, or nil while it is starting.
    var endpoint: () -> (URL, String)? = { nil }
    private(set) var registered = false
    private var busy = false
    private let hud = ShortcutHUD()
    private static let askedForAccessKey = "ToksnipAskedForAccessibility"

    func register() {
        registered = installHotKey { [weak self] in self?.run() }
    }

    static var hasAccessibility: Bool { AXIsProcessTrusted() }

    func run() {
        guard !busy else { return }
        guard let (base, key) = endpoint() else {
            hud.show("Toksnip is still starting. Try again in a moment.")
            return
        }
        busy = true
        let trusted = Self.hasAccessibility
        if !trusted { askForAccessibilityOnce() }
        Task { @MainActor in
            defer { busy = false }
            let pasteboard = NSPasteboard.general
            let saved = snapshot(pasteboard)
            var text: String?
            if trusted {
                await waitForModifierRelease()
                let before = pasteboard.changeCount
                press(CGKeyCode(kVK_ANSI_C))
                for _ in 0..<25 where pasteboard.changeCount == before {
                    try? await Task.sleep(nanoseconds: 20_000_000)
                }
                if pasteboard.changeCount == before {
                    hud.show("Select some text first, then press ⌘⇧K.")
                    return
                }
                text = pasteboard.string(forType: .string)
            } else {
                text = pasteboard.string(forType: .string)
            }
            guard let text, !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
                if trusted { restore(pasteboard, saved) }
                hud.show(trusted ? "The selection has no text." : "Copy some text first, then press ⌘⇧K.")
                return
            }
            hud.show("Shortening…", sticky: true)
            let outcome = await compress(text, base: base, key: key)
            switch outcome {
            case .failure(let message):
                if trusted { restore(pasteboard, saved) }
                hud.show(message)
            case .success(let short, let before, let after):
                guard after < before, short != text else {
                    if trusted { restore(pasteboard, saved) }
                    hud.show("Nothing to shorten here.")
                    return
                }
                let saving = "\(Int((100 * Double(before - after) / Double(before)).rounded()))% shorter · \(before) → \(after) tokens"
                pasteboard.clearContents()
                pasteboard.setString(short, forType: .string)
                if trusted {
                    press(CGKeyCode(kVK_ANSI_V))
                    try? await Task.sleep(nanoseconds: 600_000_000)
                    restore(pasteboard, saved)
                    hud.show("\(saving). ⌘Z undoes it.")
                } else {
                    hud.show("\(saving). Copied: paste it with ⌘V.\nAllow Toksnip in Privacy & Security → Accessibility to replace selected text directly.", seconds: 6)
                }
            }
        }
    }

    // MARK: - Local service

    private enum Outcome {
        case success(String, Int, Int)
        case failure(String)
    }

    private func compress(_ text: String, base: URL, key: String) async -> Outcome {
        var request = URLRequest(url: base.appendingPathComponent("compress"), timeoutInterval: 60)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpShouldHandleCookies = false  // keep our session cookie; do not let URLSession replace it
        request.setValue("toksnip_session=\(key)", forHTTPHeaderField: "Cookie")
        let body: [String: Any] = ["text": text, "method": "auto", "level": "medium", "tokenizers": ["gpt-4o"]]
        request.httpBody = try? JSONSerialization.data(withJSONObject: body)
        do {
            let (data, response) = try await URLSession.shared.data(for: request)
            let json = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any] ?? [:]
            guard (response as? HTTPURLResponse)?.statusCode == 200 else {
                return .failure((json["detail"] as? String) ?? "Toksnip could not shorten this text.")
            }
            guard let short = json["compressed"] as? String,
                  let counts = (json["tokens"] as? [String: Any])?["gpt-4o"] as? [String: Any],
                  let before = counts["before"] as? Int, let after = counts["after"] as? Int else {
                return .failure("Toksnip sent an unexpected reply.")
            }
            return .success(short, before, after)
        } catch {
            return .failure("Could not reach the local Toksnip service.")
        }
    }

    // MARK: - Clipboard and keys

    private func snapshot(_ pasteboard: NSPasteboard) -> [NSPasteboardItem] {
        (pasteboard.pasteboardItems ?? []).map { item in
            let copy = NSPasteboardItem()
            for type in item.types {
                if let data = item.data(forType: type) { copy.setData(data, forType: type) }
            }
            return copy
        }
    }

    private func restore(_ pasteboard: NSPasteboard, _ items: [NSPasteboardItem]) {
        pasteboard.clearContents()
        if !items.isEmpty { pasteboard.writeObjects(items) }
    }

    /// Wait until ⌘ and ⇧ from the shortcut are released, so the target app sees a plain ⌘C / ⌘V.
    private func waitForModifierRelease() async {
        for _ in 0..<50 {
            if NSEvent.modifierFlags.intersection([.command, .shift, .option, .control]).isEmpty { return }
            try? await Task.sleep(nanoseconds: 20_000_000)
        }
    }

    private func press(_ key: CGKeyCode) {
        let source = CGEventSource(stateID: .combinedSessionState)
        for down in [true, false] {
            let event = CGEvent(keyboardEventSource: source, virtualKey: key, keyDown: down)
            event?.flags = .maskCommand
            event?.post(tap: .cghidEventTap)
        }
    }

    private func askForAccessibilityOnce() {
        guard !UserDefaults.standard.bool(forKey: Self.askedForAccessKey) else { return }
        UserDefaults.standard.set(true, forKey: Self.askedForAccessKey)
        let options = [kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String: true] as CFDictionary
        _ = AXIsProcessTrustedWithOptions(options)
    }
}

// MARK: - Global hot key (Carbon: works without any permission)

nonisolated(unsafe) private var hotKeyAction: (() -> Void)?
nonisolated(unsafe) private var hotKeyRef: EventHotKeyRef?

private func installHotKey(_ action: @escaping () -> Void) -> Bool {
    hotKeyAction = action
    var spec = EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed))
    let handler: EventHandlerUPP = { _, _, _ in
        DispatchQueue.main.async { hotKeyAction?() }
        return noErr
    }
    guard InstallEventHandler(GetApplicationEventTarget(), handler, 1, &spec, nil, nil) == noErr else { return false }
    let id = EventHotKeyID(signature: OSType(0x544B_534E), id: 1)  // "TKSN"
    return RegisterEventHotKey(UInt32(kVK_ANSI_K), UInt32(cmdKey | shiftKey), id,
                               GetApplicationEventTarget(), 0, &hotKeyRef) == noErr
}

// MARK: - Small notice at the top of the screen

@MainActor
final class ShortcutHUD {
    private var panel: NSPanel?
    private let label = NSTextField(wrappingLabelWithString: "")
    private var hideTimer: Timer?

    func show(_ message: String, sticky: Bool = false, seconds: TimeInterval = 3) {
        NSLog("Toksnip shortcut: %@", message)
        let panel = self.panel ?? makePanel()
        label.stringValue = message
        let width: CGFloat = 420
        let size = label.sizeThatFits(NSSize(width: width - 32, height: 400))
        let height = size.height + 24
        if let screen = NSScreen.main {
            let frame = screen.visibleFrame
            panel.setFrame(NSRect(x: frame.midX - width / 2, y: frame.maxY - height - 16, width: width, height: height), display: true)
        }
        panel.alphaValue = 1
        panel.orderFrontRegardless()
        hideTimer?.invalidate()
        if !sticky {
            hideTimer = Timer.scheduledTimer(withTimeInterval: seconds, repeats: false) { [weak self] _ in
                Task { @MainActor in self?.panel?.orderOut(nil) }
            }
        }
    }

    private func makePanel() -> NSPanel {
        let panel = NSPanel(contentRect: .zero, styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: true)
        panel.level = .statusBar
        panel.isOpaque = false
        panel.backgroundColor = .clear
        panel.hasShadow = true
        panel.ignoresMouseEvents = true
        panel.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]
        let box = NSVisualEffectView()
        box.material = .hudWindow
        box.state = .active
        box.wantsLayer = true
        box.layer?.cornerRadius = 12
        label.font = .systemFont(ofSize: 13, weight: .medium)
        label.textColor = .labelColor
        label.translatesAutoresizingMaskIntoConstraints = false
        box.addSubview(label)
        NSLayoutConstraint.activate([
            label.leadingAnchor.constraint(equalTo: box.leadingAnchor, constant: 16),
            label.trailingAnchor.constraint(equalTo: box.trailingAnchor, constant: -16),
            label.centerYAnchor.constraint(equalTo: box.centerYAnchor),
        ])
        panel.contentView = box
        self.panel = panel
        return panel
    }
}
