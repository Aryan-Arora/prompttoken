import AppKit
import ApplicationServices
import Carbon.HIToolbox  // kVK_ANSI_C / kVK_ANSI_V key codes

/// Runs the Toksnip shortcut: shortens the selected text (or the clipboard) and shows a preview.
///
/// With the Accessibility permission, the selection is copied, read, and the clipboard is put back
/// at once. "Replace" pastes the shorter text over the selection (⌘Z undoes it in most apps).
/// Without it, macOS does not let Toksnip read another app's selection, so the shortcut reads the
/// clipboard and only offers "Copy". Nothing leaves the Mac: the text goes only to the app's own local service.
@MainActor
final class CompressShortcut {
    /// The local service address and session key, or nil while it is starting.
    var endpoint: () -> (URL, String)? = { nil }
    /// Called after a shortened text was taken and counted.
    var onUsed: (() -> Void)?
    let preview = PreviewPanel()
    private var busy = false
    /// Bumped on every run and on cancel, so a stale run does nothing once it is superseded.
    private var generation = 0
    private var request: Task<Void, Never>?
    private static let askedForAccessKey = "ToksnipAskedForAccessibility"
    /// Terminals cannot have a selection replaced by a paste, so only Copy is offered there.
    private static let terminals: Set<String> = [
        "com.apple.Terminal", "com.googlecode.iterm2", "dev.warp.Warp-Stable", "dev.warp.Warp",
        "net.kovidgoyal.kitty", "com.mitchellh.ghostty", "org.alacritty", "com.github.wez.wezterm",
    ]

    init() {
        preview.onLoadingCancelled = { [weak self] in self?.cancel() }
    }

    static var hasAccessibility: Bool { AXIsProcessTrusted() }

    private var keyName: String { HotKeyCenter.shared.current?.display ?? "the shortcut" }

    func run() {
        guard !busy else { return }
        guard let (base, key) = endpoint() else {
            preview.showMessage("Toksnip is still starting. Try again in a moment.", seconds: 3)
            return
        }
        busy = true
        generation += 1
        let run = generation
        let trusted = Self.hasAccessibility
        if !trusted { askForAccessibilityOnce() }
        let target = NSWorkspace.shared.frontmostApplication
        let canReplace = trusted && isReplaceable(target)
        request = Task { @MainActor in
            defer {
                if run == generation {
                    busy = false
                    request = nil
                }
            }
            let pasteboard = NSPasteboard.general
            var selected: String?
            if trusted {
                await waitForModifierRelease()
                let saved = snapshot(pasteboard)
                let before = pasteboard.changeCount
                press(CGKeyCode(kVK_ANSI_C))
                for _ in 0..<25 where pasteboard.changeCount == before {
                    try? await Task.sleep(nanoseconds: 20_000_000)
                }
                guard run == generation else { return }
                guard pasteboard.changeCount != before else {
                    preview.showMessage("Select some text first, then press \(keyName).", seconds: 3)
                    return
                }
                let copied = pasteboard.changeCount
                selected = pasteboard.string(forType: .string)
                // Give the user's clipboard back at once, unless they copied something else meanwhile.
                if pasteboard.changeCount == copied { restore(pasteboard, saved) }
            } else {
                selected = pasteboard.string(forType: .string)
            }
            guard let text = selected, !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
                preview.showMessage(trusted ? "The selection has no text." : "Copy some text first, then press \(keyName).", seconds: 3)
                return
            }

            preview.showLoading()
            let outcome = await compress(text, base: base, key: key)
            guard run == generation else { return }
            // close() hides the "Shortening…" window; showMessage() alone does not.
            switch outcome {
            case .failure(let message):
                preview.close()
                preview.showMessage(message, seconds: 4)
            case .success(let short, let before, let after, let runID):
                // An empty result would delete the selection.
                guard after < before, short != text, !short.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
                    preview.close()
                    preview.showMessage("Nothing to shorten here.", seconds: 3)
                    return
                }
                let saving = "\(Int((100 * Double(before - after) / Double(before)).rounded()))% shorter · \(before) → \(after) tokens"
                let content = PreviewContent(original: text, compressed: short, before: before, after: after)
                let choice = await preview.show(content, canReplace: canReplace)
                guard run == generation else { return }
                switch choice {
                case .cancel:
                    break
                case .copy:
                    count(runID, base: base, key: key)
                    copy(short)
                    preview.showMessage("\(saving). Copied: paste it with ⌘V.", seconds: 4)
                case .replace:
                    count(runID, base: base, key: key)
                    await replace(short, saving: saving, target: target, canReplace: canReplace)
                }
            }
        }
    }

    /// Esc while the text is being shortened: drop the request. Nothing changes.
    private func cancel() {
        guard busy else { return }
        generation += 1
        busy = false
        request?.cancel()
        request = nil
        preview.close()
    }

    // MARK: - Replace and copy

    /// Pastes over the selection if the app the user started from is still in front; otherwise copies.
    private func replace(_ short: String, saving: String, target: NSRunningApplication?, canReplace: Bool) async {
        let pasteboard = NSPasteboard.general
        // The panel has just closed; give the target app time to become key again before we paste.
        try? await Task.sleep(nanoseconds: 120_000_000)
        await waitForModifierRelease()
        guard canReplace, let target, NSWorkspace.shared.frontmostApplication?.processIdentifier == target.processIdentifier else {
            copy(short)
            if let target, canReplace {
                preview.showMessage("\(saving). \(target.localizedName ?? "The app") is no longer in front. Copied: paste it with ⌘V.", seconds: 5)
            } else {
                preview.showMessage("\(saving). Copied: paste it with ⌘V.", seconds: 4)
            }
            return
        }
        let saved = snapshot(pasteboard)
        pasteboard.clearContents()
        pasteboard.setString(short, forType: .string)
        let ours = pasteboard.changeCount
        press(CGKeyCode(kVK_ANSI_V))
        try? await Task.sleep(nanoseconds: 600_000_000)
        if pasteboard.changeCount == ours { restore(pasteboard, saved) }
        preview.showMessage("\(saving). ⌘Z undoes it.", seconds: 4)
    }

    private func copy(_ text: String) {
        let pasteboard = NSPasteboard.general
        pasteboard.clearContents()
        pasteboard.setString(text, forType: .string)
    }

    private func isReplaceable(_ app: NSRunningApplication?) -> Bool {
        guard let app else { return false }
        if app.processIdentifier == ProcessInfo.processInfo.processIdentifier { return false }
        guard let id = app.bundleIdentifier else { return true }
        return !Self.terminals.contains(id)
    }

    // MARK: - Local service

    private enum Outcome {
        case success(String, Int, Int, String?)
        case failure(String)
    }

    private func compress(_ text: String, base: URL, key: String) async -> Outcome {
        var request = URLRequest(url: base.appendingPathComponent("compress"), timeoutInterval: 60)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.setValue("shortcut", forHTTPHeaderField: "X-Toksnip-Source")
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
            return .success(short, before, after, json["run_id"] as? String)
        } catch {
            return .failure("Could not reach the local Toksnip service.")
        }
    }

    /// Adds the run to the stats on this Mac. Only runs the user takes count; a cancelled preview does not.
    private func count(_ runID: String?, base: URL, key: String) {
        guard let runID else { return }
        var request = URLRequest(url: base.appendingPathComponent("local/runs/\(runID)/used"), timeoutInterval: 5)
        request.httpMethod = "POST"
        request.httpShouldHandleCookies = false
        request.setValue("toksnip_session=\(key)", forHTTPHeaderField: "Cookie")
        Task { @MainActor [weak self] in
            _ = try? await URLSession.shared.data(for: request)
            self?.onUsed?()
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

    /// Wait until the shortcut's modifier keys are released, so the target app sees a plain ⌘C / ⌘V.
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
