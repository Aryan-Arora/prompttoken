import AppKit
import ApplicationServices
import Carbon.HIToolbox  // key codes and keyboard layouts

/// Runs the Toksnip shortcut: shortens the selected text, or the text box the user is typing in, and shows a preview.
///
/// With the Accessibility permission, the selection is copied, read, and the clipboard is put back
/// at once. "Use Short" pastes the shorter text over the selection (⌘Z undoes it in most apps).
/// With nothing selected, a short text box is taken whole (see TextBox). It is only read at first;
/// it is selected and pasted over once the user chooses "Use Short". With an empty box, a long
/// text on the clipboard is taken instead, so the shortcut can stand in for ⌘V in a chat app.
/// Without the permission, macOS does not let Toksnip read another app's selection, so the shortcut reads the
/// clipboard and only offers "Copy Short". Nothing leaves the Mac: the text goes only to the app's own local service.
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
        if let front = NSWorkspace.shared.frontmostApplication { TextBox.prepare(front) }
        _ = NSWorkspace.shared.notificationCenter.addObserver(
            forName: NSWorkspace.didActivateApplicationNotification, object: nil, queue: .main
        ) { note in
            guard let app = note.userInfo?[NSWorkspace.applicationUserInfoKey] as? NSRunningApplication else { return }
            MainActor.assumeIsolated { TextBox.prepare(app) }
        }
    }

    static var hasAccessibility: Bool { AXIsProcessTrusted() }

    private var selectFirst: String { "Select the text you want, then press \(keyName)." }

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
                    TextBox.finish()
                }
            }
            guard var source = await findText(target: target, trusted: trusted, canReplace: canReplace, run: run) else { return }
            var clipboard = source.kind == .clipboard ? nil : longClipboard(besides: source.text)
            while true {
                preview.showLoading()
                let outcome = await compress(source.text, question: source.question, base: base, key: key)
                guard run == generation else { return }
                // close() hides the "Shortening…" window; showMessage() alone does not.
                switch outcome {
                case .failure(let message):
                    preview.close()
                    preview.showMessage(message, seconds: 4)
                    return
                case .success(let result):
                    // An empty result would delete the selection.
                    guard result.after < result.before, result.text != source.text,
                          !result.text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
                        // A short question with a document waiting on the clipboard: go on to the document.
                        if let next = clipboard {
                            source = Source(text: next, kind: .clipboard, question: Self.question(in: source.text), separator: "\n\n")
                            clipboard = nil
                            continue
                        }
                        preview.close()
                        preview.showMessage("Nothing to shorten here.", seconds: 3)
                        return
                    }
                    let saving = "\(Int((100 * Double(result.before - result.after) / Double(result.before)).rounded()))% shorter · \(result.before) → \(result.after) tokens"
                    let content = PreviewContent(original: source.text, compressed: result.text, before: result.before,
                                                 after: result.after, source: source.kind, removed: result.removed,
                                                 lost: result.lost, offersClipboard: clipboard != nil)
                    let choice = await preview.show(content, canReplace: canReplace)
                    guard run == generation else { return }
                    switch choice {
                    case .cancel:
                        return
                    case .clipboard:
                        guard let next = clipboard else { return }
                        source = Source(text: next, kind: .clipboard, question: Self.question(in: source.text), separator: "\n\n")
                        clipboard = nil
                    case .copy:
                        count(result.runID, base: base, key: key)
                        copy(result.text)
                        preview.showMessage("\(saving). Copied: paste it with ⌘V.", seconds: 4)
                        return
                    case .replace:
                        count(result.runID, base: base, key: key)
                        await replace(source.separator + result.text, saving: saving, target: target, box: source.box, canReplace: canReplace)
                        return
                    }
                }
            }
        }
    }

    // MARK: - Finding the text

    /// The text to shorten, and where it came from.
    private struct Source {
        let text: String
        let kind: PreviewContent.Source
        /// What the user asks about the text, if they typed that in the box next to it.
        var question = ""
        /// Goes in front of the short text, to keep it apart from what is typed in the box.
        var separator = ""
        var box: TextBox?
    }

    /// Below this, text on the clipboard is not offered: it is hardly worth shortening.
    private static let longEnough = 1_500

    /// The selection, else the text box, else a long text on the clipboard. Shows a message when there is none.
    private func findText(target: NSRunningApplication?, trusted: Bool, canReplace: Bool, run: Int) async -> Source? {
        let pasteboard = NSPasteboard.general
        guard trusted else {
            guard let text = pasteboard.string(forType: .string), !Self.isBlank(text) else {
                preview.showMessage("Copy some text first, then press \(keyName).", seconds: 3)
                return nil
            }
            return Source(text: text, kind: .clipboard)
        }
        if canReplace, let target {
            // The first time in an app can take a moment.
            let wait = Task { @MainActor in
                try? await Task.sleep(nanoseconds: 400_000_000)
                if !Task.isCancelled { preview.showMessage("Reading your text…", seconds: 4) }
            }
            let reading = await TextBox.read(target)
            wait.cancel()
            guard run == generation else { return nil }
            switch reading {
            case .box(var box):
                if box.mayBeCut {
                    guard let whole = await copyWhole(box) else {
                        preview.showMessage("\(TextBox.longText), then press \(keyName).", seconds: 4)
                        return nil
                    }
                    box.text = whole
                }
                return Source(text: box.text, kind: .textBox, box: box)
            case .empty:
                if let text = longClipboard() { return Source(text: text, kind: .clipboard) }
                preview.showMessage("Type a prompt or copy a long text first, then press \(keyName).", seconds: 4)
                return nil
            case .refused(let reason):
                preview.showMessage(reason.hasSuffix(".") ? reason : "\(reason), then press \(keyName).", seconds: 4)
                return nil
            case .unknown:
                break
            }
        }
        await waitForModifierRelease()
        let saved = snapshot(pasteboard)
        let before = pasteboard.changeCount
        press("c")
        for _ in 0..<25 where pasteboard.changeCount == before {
            try? await Task.sleep(nanoseconds: 20_000_000)
        }
        guard run == generation else { return nil }
        guard pasteboard.changeCount != before else {
            // An app that does not describe its text box, with a document ready to paste.
            if canReplace, let text = longClipboard() { return Source(text: text, kind: .clipboard) }
            preview.showMessage(selectFirst, seconds: 3)
            return nil
        }
        let onlyTheLine = isCopyWithoutSelection(pasteboard)
        let copied = pasteboard.changeCount
        let text = pasteboard.string(forType: .string) ?? ""
        // Give the user's clipboard back at once, unless they copied something else meanwhile.
        if pasteboard.changeCount == copied { restore(pasteboard, saved) }
        guard !onlyTheLine else {
            preview.showMessage(selectFirst, seconds: 3)
            return nil
        }
        guard !Self.isBlank(text) else {
            preview.showMessage("The selection has no text.", seconds: 3)
            return nil
        }
        return Source(text: text, kind: .selection)
    }

    /// The full text of a box that reports only its start: select everything, copy, and let go of the selection.
    private func copyWhole(_ box: TextBox) async -> String? {
        await waitForModifierRelease()
        guard await selectAll(box) else { return nil }
        let pasteboard = NSPasteboard.general
        let saved = snapshot(pasteboard)
        let before = pasteboard.changeCount
        press("c")
        for _ in 0..<50 where pasteboard.changeCount == before {
            try? await Task.sleep(nanoseconds: 20_000_000)
        }
        var text: String?
        if pasteboard.changeCount != before {
            text = pasteboard.string(forType: .string)
            restore(pasteboard, saved)
        }
        // The right arrow puts the cursor at the end. Left selected, the next key typed would delete it all.
        post(CGKeyCode(kVK_RightArrow), flags: [])
        guard let text, box.isWhole(text) else { return nil }
        return text
    }

    private static func isBlank(_ text: String) -> Bool {
        text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }

    /// A long text the user copied, unless it is already part of `text`. Password managers mark what they copy;
    /// that is never read.
    private func longClipboard(besides text: String = "") -> String? {
        let pasteboard = NSPasteboard.general
        let hidden = ["org.nspasteboard.ConcealedType", "org.nspasteboard.TransientType"].map(NSPasteboard.PasteboardType.init(rawValue:))
        guard pasteboard.availableType(from: hidden) == nil,
              let copied = pasteboard.string(forType: .string), copied.utf16.count >= Self.longEnough,
              !Self.isBlank(copied), !text.contains(copied.trimmingCharacters(in: .whitespacesAndNewlines)) else { return nil }
        return copied
    }

    /// The typed text, if it is one short question about a part of the document. A request about the whole text,
    /// such as a summary, gives "": picking the matching sentences would drop most of what it needs.
    static func question(in typed: String) -> String {
        let message = typed.split(whereSeparator: \.isWhitespace).joined(separator: " ")
        func has(_ pattern: String) -> Bool {
            message.range(of: "\\b(?:\(pattern))\\b", options: [.regularExpression, .caseInsensitive]) != nil
        }
        let whole = "summar\\w*|overview|about|outline|review\\w*|proofread\\w*|typos?|grammar|translat\\w*|rewrit\\w*|rephras\\w*"
            + "|edit\\w*|fix\\w*|chang\\w*|updat\\w*|improv\\w*|add|remov\\w*|delet\\w*|convert\\w*|compar\\w*|every\\w*"
            + "|all|list|main|key|whole|entire|say|says|contents?"
        guard message.count <= 300, message.filter({ $0 == "?" }).count <= 1,
              has("what|which|who|whom|whose|when|where|why|how"), !has(whole) else { return "" }
        return message
    }

    /// Esc while the text is being shortened: drop the request. Nothing changes.
    private func cancel() {
        guard busy else { return }
        generation += 1
        busy = false
        TextBox.finish()
        request?.cancel()
        request = nil
        preview.close()
    }

    // MARK: - Replace and copy

    /// Pastes over the selection if the app the user started from is still in front; otherwise copies.
    private func replace(_ short: String, saving: String, target: NSRunningApplication?, box: TextBox?,
                         canReplace: Bool) async {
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
        if let box, await !selectAll(box) {
            copy(short)
            preview.showMessage("\(saving). The text box changed, so nothing was replaced. Copied: paste it with ⌘V.", seconds: 5)
            return
        }
        let saved = snapshot(pasteboard)
        pasteboard.clearContents()
        pasteboard.setString(short, forType: .string)
        let ours = pasteboard.changeCount
        press("v")
        try? await Task.sleep(nanoseconds: 600_000_000)
        if pasteboard.changeCount == ours { restore(pasteboard, saved) }
        preview.showMessage("\(saving). ⌘Z undoes it.", seconds: 4)
    }

    /// Selects everything in the box, but only if it still holds the text the user saw in the preview.
    private func selectAll(_ box: TextBox) async -> Bool {
        // The app may need a moment to put the cursor back in the box after the panel closes.
        for _ in 0..<15 where !box.isUnchanged {
            try? await Task.sleep(nanoseconds: 20_000_000)
        }
        guard box.isUnchanged, press("a") else { return false }
        for _ in 0..<25 {
            if box.hasSelection { return box.isUnchanged }
            try? await Task.sleep(nanoseconds: 20_000_000)
        }
        return false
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

    private struct Shortened {
        let text: String
        let before: Int
        let after: Int
        let runID: String?
        /// The parts of the long text that were left out.
        let removed: [NSRange]
        /// How many numbers, names and rules are among them.
        let lost: Int
    }

    private enum Outcome {
        case success(Shortened)
        case failure(String)
    }

    private func compress(_ text: String, question: String, base: URL, key: String) async -> Outcome {
        var request = URLRequest(url: base.appendingPathComponent("compress"), timeoutInterval: 60)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.setValue("shortcut", forHTTPHeaderField: "X-Toksnip-Source")
        request.httpShouldHandleCookies = false  // keep our session cookie; do not let URLSession replace it
        request.setValue("toksnip_session=\(key)", forHTTPHeaderField: "Cookie")
        var body: [String: Any] = ["text": text, "method": "auto", "level": "medium", "tokenizers": ["gpt-4o"]]
        if !question.isEmpty { body["query"] = question }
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
            let removed = Self.removedParts(of: text, short: short, segments: json["segments"] as? [[String: Any]] ?? [])
            return .success(Shortened(text: short, before: before, after: after, runID: json["run_id"] as? String,
                                      removed: removed, lost: (json["lost"] as? [Any])?.count ?? 0))
        } catch {
            return .failure("Could not reach the local Toksnip service.")
        }
    }

    /// Where the words that were left out are in the long text. `toksnip edit` marks them the same way.
    private static func removedParts(of long: String, short: String, segments: [[String: Any]]) -> [NSRange] {
        var parts: [NSRange] = []
        var at = 0
        var rebuilt = ""
        for segment in segments {
            guard let kind = segment["kind"] as? String, kind != "added", let text = segment["text"] as? String else { continue }
            let length = text.utf16.count
            if kind == "removed" { parts.append(NSRange(location: at, length: length)) }
            at += length
            rebuilt += text
        }
        if rebuilt == long { return parts }
        // A log's comparison does not always repeat the text exactly: go by whole lines instead.
        let kept = Set(short.components(separatedBy: "\n"))
        parts = []
        at = 0
        for line in long.components(separatedBy: "\n") {
            let length = line.utf16.count
            if length > 0, !kept.contains(line) { parts.append(NSRange(location: at, length: length)) }
            at += length + 1
        }
        return parts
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

    /// VS Code and editors built on it copy the whole line when nothing is selected, and say so on the clipboard.
    /// Pasting over that would add a second line instead of replacing the first.
    private func isCopyWithoutSelection(_ pasteboard: NSPasteboard) -> Bool {
        guard let data = pasteboard.data(forType: NSPasteboard.PasteboardType("org.chromium.web-custom-data")),
              let marker = "\"isFromEmptySelection\":true".data(using: .utf16LittleEndian) else { return false }
        return data.range(of: marker) != nil
    }

    /// Presses ⌘ and a letter. The key is looked up in the user's keyboard layout, because the same key
    /// is A on one keyboard and Q on another, and ⌘Q would quit the app.
    @discardableResult
    private func press(_ letter: Character) -> Bool {
        guard let key = keyCode(for: letter) else { return false }
        post(key, flags: .maskCommand)
        return true
    }

    private func post(_ key: CGKeyCode, flags: CGEventFlags) {
        // A private source: with a shared one, macOS goes on thinking ⌘ is held down after the paste.
        let source = CGEventSource(stateID: .privateState)
        for down in [true, false] {
            let event = CGEvent(keyboardEventSource: source, virtualKey: key, keyDown: down)
            event?.flags = flags
            event?.post(tap: .cghidEventTap)
        }
    }

    private func keyCode(for letter: Character) -> CGKeyCode? {
        guard let source = TISCopyCurrentKeyboardLayoutInputSource()?.takeRetainedValue(),
              let property = TISGetInputSourceProperty(source, kTISPropertyUnicodeKeyLayoutData) else {
            return Self.standardKeys[letter]
        }
        let layout = Unmanaged<CFData>.fromOpaque(property).takeUnretainedValue() as Data
        return layout.withUnsafeBytes { bytes -> CGKeyCode? in
            guard let table = bytes.bindMemory(to: UCKeyboardLayout.self).baseAddress else { return nil }
            for code in 0..<CGKeyCode(128) {
                var dead: UInt32 = 0
                var length = 0
                var characters = [UniChar](repeating: 0, count: 4)
                // With ⌘ held, layouts for other scripts give Latin letters, as menu shortcuts do.
                let status = UCKeyTranslate(table, code, UInt16(kUCKeyActionDown), UInt32(cmdKey >> 8),
                                            UInt32(LMGetKbdType()), OptionBits(kUCKeyTranslateNoDeadKeysMask),
                                            &dead, characters.count, &length, &characters)
                if status == noErr, length == 1, String(utf16CodeUnits: characters, count: 1) == String(letter) { return code }
            }
            return nil
        }
    }

    /// Where the letters are on a US keyboard, for input sources that do not describe their layout.
    private static let standardKeys: [Character: CGKeyCode] = ["c": CGKeyCode(kVK_ANSI_C), "v": CGKeyCode(kVK_ANSI_V)]

    private func askForAccessibilityOnce() {
        guard !UserDefaults.standard.bool(forKey: Self.askedForAccessKey) else { return }
        UserDefaults.standard.set(true, forKey: Self.askedForAccessKey)
        let options = [kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String: true] as CFDictionary
        _ = AXIsProcessTrustedWithOptions(options)
    }
}
