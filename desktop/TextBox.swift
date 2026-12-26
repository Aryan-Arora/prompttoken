import AppKit
import ApplicationServices

/// The text box the user is typing in, read through the Accessibility permission.
///
/// Used when nothing is selected. It only ever takes a box that is safe to take whole: editable, short,
/// not a password, and not a document. Reading it changes neither the text, the cursor nor the clipboard.
@MainActor
struct TextBox {
    enum Reading {
        /// Nothing is selected and the whole box can be taken.
        case box(TextBox)
        /// The cursor is in a box without text.
        case empty
        /// Nothing is selected, and the box must not be taken whole. The text says what to do instead.
        case refused(String)
        /// Some text is selected, or the app does not say. The caller tries a normal copy.
        case unknown
    }

    /// About 2,500 tokens. A typed prompt fits; a long document does not.
    private static let limit = 10_000
    /// Chromium reports at most this many characters of a text box and does not say that it left some out.
    private static let reportedAtMost = 10_000
    /// In a chat with an AI the box is always the prompt, also with a document pasted into it.
    private static let chatLimit = 200_000
    private static let chatApps: Set<String> = [
        "com.anthropic.claudefordesktop", "com.openai.chat", "ai.perplexity.mac", "com.google.GeminiMacOS",
    ]
    private static let chatSites = [
        "claude.ai", "chatgpt.com", "gemini.google.com", "perplexity.ai", "copilot.microsoft.com",
        "chat.deepseek.com", "chat.mistral.ai", "grok.com",
    ]

    /// What the box holds. The caller replaces it with the full text when `mayBeCut` is true.
    var text: String
    /// What the box reported when it was read, to notice a change later.
    private let reported: String
    private let element: AXUIElement
    private let app: AXUIElement

    /// Editors where the focused "text box" is a whole document, also when it has not been saved yet.
    private static let documentApps: Set<String> = [
        "com.apple.TextEdit", "com.apple.Notes", "com.apple.iWork.Pages", "com.apple.iWork.Numbers",
        "com.apple.iWork.Keynote", "com.apple.dt.Xcode", "com.apple.ScriptEditor2",
        "com.microsoft.Word", "com.microsoft.Excel", "com.microsoft.Powerpoint", "com.microsoft.onenote.mac",
        "com.microsoft.VSCode", "com.microsoft.VSCodeInsiders", "com.vscodium", "com.todesktop.230313mzl4w4u92",
        "com.exafunction.windsurf", "dev.zed.Zed", "com.sublimetext.3", "com.sublimetext.4", "com.barebones.bbedit",
        "com.panic.Nova", "com.coteditor.CotEditor", "org.vim.MacVim", "org.libreoffice.script",
        "md.obsidian", "notion.id", "net.shinyfrog.bear", "com.ulyssesapp.mac", "com.literatureandlatte.scrivener3",
        "pro.writer.mac", "abnerworks.Typora", "com.lukilabs.lukiapp",
    ]
    /// Websites where the focused box is a document.
    private static let documentSites = [
        "docs.google.com", "notion.so", "notion.com", "notion.site", "coda.io", "quip.com", "paper.dropbox.com",
        "hackmd.io", "overleaf.com", "vscode.dev", "github.dev", "officeapps.live.com", "word.cloud.microsoft",
    ]

    static func read(_ target: NSRunningApplication) async -> Reading {
        let app = AXUIElementCreateApplication(target.processIdentifier)
        AXUIElementSetMessagingTimeout(app, 0.5)
        guard let focused = await focusedElement(app, bundleID: target.bundleIdentifier) else { return .unknown }
        AXUIElementSetMessagingTimeout(focused, 0.5)
        guard let role = string(focused, kAXRoleAttribute),
              [kAXTextAreaRole, kAXTextFieldRole, kAXComboBoxRole].contains(role) else { return .unknown }
        if string(focused, kAXSubroleAttribute) == kAXSecureTextFieldSubrole {
            return .refused("Toksnip does not read password boxes.")
        }
        // Both must agree that nothing is selected. Otherwise a normal copy decides.
        guard let selected = selection(focused)?.length, selected == 0,
              (string(focused, kAXSelectedTextAttribute) ?? "").isEmpty else { return .unknown }
        guard isEditable(focused) else { return .unknown }
        if isDocument(focused, bundleID: target.bundleIdentifier) {
            return .refused("This looks like a document. Select the part you want")
        }
        let limit = isChat(focused, bundleID: target.bundleIdentifier) ? chatLimit : limit
        // Ask for the length first, so a huge text is not copied over just to be refused.
        if let length = number(focused, kAXNumberOfCharactersAttribute), length >= limit { return tooLong }
        guard let text = string(focused, kAXValueAttribute) else { return .unknown }
        if text.utf16.count >= limit { return tooLong }
        if text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
            || text == string(focused, kAXPlaceholderValueAttribute) || isHint(text, focused) {
            return .empty
        }
        return .box(TextBox(text: text, reported: text, element: focused, app: app))
    }

    /// True while the user is still in the same box and it holds the text that was shortened.
    var isUnchanged: Bool {
        guard let focused = Self.element(app, kAXFocusedUIElementAttribute), CFEqual(focused, element) else { return false }
        return Self.string(element, kAXValueAttribute) == reported
    }

    /// True when the box can hold more than it reported. Using that text would lose the rest.
    var mayBeCut: Bool { reported.utf16.count >= Self.reportedAtMost }

    /// True if `copied` is the whole box: it starts with what the box reported and is at least as long.
    /// Line breaks are ignored, because apps copy them in different ways.
    func isWhole(_ copied: String) -> Bool {
        func letters(_ text: String) -> String { String(text.filter { !$0.isWhitespace }) }
        let all = letters(copied), known = letters(reported)
        return all.count >= known.count && all.hasPrefix(known.prefix(1_000))
    }

    /// True once Select All has reached this box.
    var hasSelection: Bool { (Self.selection(element)?.length ?? 0) > 0 }

    // MARK: - Apps built on Chromium

    private static let browsers: Set<String> = [
        "com.google.Chrome", "com.google.Chrome.beta", "com.google.Chrome.canary", "org.chromium.Chromium",
        "com.microsoft.edgemac", "com.brave.Browser", "company.thebrowser.Browser", "company.thebrowser.dia",
        "com.vivaldi.Vivaldi", "com.operasoftware.Opera", "ai.perplexity.comet", "com.openai.atlas",
    ]
    private static var wokenBrowser: AXUIElement?
    private static var switchOff: Task<Void, Never>?

    /// Asks an AI chat app to describe its contents as soon as the user switches to it. It needs about two seconds
    /// the first time, which would otherwise pass after the first press of the shortcut.
    static func prepare(_ app: NSRunningApplication) {
        guard AXIsProcessTrusted(), let id = app.bundleIdentifier, chatApps.contains(id) else { return }
        AXUIElementSetAttributeValue(AXUIElementCreateApplication(app.processIdentifier),
                                     "AXManualAccessibility" as CFString, kCFBooleanTrue)
    }

    /// The element with the cursor. Apps built on Chromium describe their contents only after being asked:
    /// Electron apps such as Claude through Electron's documented switch, browsers through the one VoiceOver uses.
    private static func focusedElement(_ app: AXUIElement, bundleID: String?) async -> AXUIElement? {
        if let found = element(app, kAXFocusedUIElementAttribute) { return found }
        if let bundleID, browsers.contains(bundleID) {
            AXUIElementSetAttributeValue(app, "AXEnhancedUserInterface" as CFString, kCFBooleanTrue)
            wokenBrowser = app
        } else {
            AXUIElementSetAttributeValue(app, "AXManualAccessibility" as CFString, kCFBooleanTrue)
        }
        for _ in 0..<100 {
            try? await Task.sleep(nanoseconds: 50_000_000)
            if let found = element(app, kAXFocusedUIElementAttribute) { return found }
        }
        return nil
    }

    /// Turns the browser's switch off after five minutes without the shortcut, because window managers misbehave
    /// while it is on. Not at once: the browser needs seconds to switch on again.
    static func finish() {
        guard let app = wokenBrowser else { return }
        switchOff?.cancel()
        switchOff = Task { @MainActor in
            try? await Task.sleep(nanoseconds: 300_000_000_000)
            guard !Task.isCancelled else { return }
            AXUIElementSetAttributeValue(app, "AXEnhancedUserInterface" as CFString, kCFBooleanFalse)
            wokenBrowser = nil
        }
    }

    // MARK: - Checks

    private static let tooLong = Reading.refused(longText)
    static let longText = "This text box holds a long text. Select the part you want"

    /// The grey hint in an empty chat box, such as "How can I help you today?". Chromium reports it as if it had
    /// been typed. The cursor is then in front of it, while after typing it is behind the text.
    private static func isHint(_ text: String, _ element: AXUIElement) -> Bool {
        text.utf16.count < 120 && !text.trimmingCharacters(in: .newlines).contains("\n") && selection(element)?.location == 0
    }

    private static func isEditable(_ element: AXUIElement) -> Bool {
        var settable = DarwinBoolean(false)
        return AXUIElementIsAttributeSettable(element, kAXValueAttribute as CFString, &settable) == .success && settable.boolValue
    }

    private static func isDocument(_ focused: AXUIElement, bundleID: String?) -> Bool {
        if let bundleID, documentApps.contains(bundleID) || bundleID.hasPrefix("com.jetbrains.") { return true }
        // A window that shows a file names it here. Browsers put the page's web address here instead.
        if let window = element(focused, kAXWindowAttribute), let document = string(window, kAXDocumentAttribute),
           document.hasPrefix("file:") || document.hasPrefix("/") {
            // A local web page is not a document being edited.
            if webAddress(focused) == nil { return true }
        }
        return isOn(documentSites, focused)
    }

    private static func isChat(_ focused: AXUIElement, bundleID: String?) -> Bool {
        if let bundleID, chatApps.contains(bundleID) { return true }
        return isOn(chatSites, focused)
    }

    private static func isOn(_ sites: [String], _ focused: AXUIElement) -> Bool {
        guard let host = webAddress(focused)?.host?.lowercased() else { return false }
        return sites.contains { host == $0 || host.hasSuffix(".\($0)") }
    }

    /// The address of the web page around the box, or nil outside a web page. Used only for the lists above.
    private static func webAddress(_ start: AXUIElement) -> URL? {
        var current: AXUIElement? = start
        var address: URL?
        // The outermost page counts: an editor often sits in a frame of its own.
        for _ in 0..<60 {
            guard let here = current else { break }
            if string(here, kAXRoleAttribute) == "AXWebArea", let url = value(here, kAXURLAttribute) as? URL { address = url }
            current = element(here, kAXParentAttribute)
        }
        return address
    }

    // MARK: - Reading attributes

    private static func value(_ element: AXUIElement, _ name: String) -> CFTypeRef? {
        var result: CFTypeRef?
        return AXUIElementCopyAttributeValue(element, name as CFString, &result) == .success ? result : nil
    }

    private static func string(_ element: AXUIElement, _ name: String) -> String? { value(element, name) as? String }

    private static func number(_ element: AXUIElement, _ name: String) -> Int? { value(element, name) as? Int }

    private static func element(_ parent: AXUIElement, _ name: String) -> AXUIElement? {
        guard let found = value(parent, name), CFGetTypeID(found) == AXUIElementGetTypeID() else { return nil }
        return (found as! AXUIElement)
    }

    private static func selection(_ element: AXUIElement) -> CFRange? {
        guard let found = value(element, kAXSelectedTextRangeAttribute), CFGetTypeID(found) == AXValueGetTypeID() else { return nil }
        var range = CFRange()
        return AXValueGetValue(found as! AXValue, .cfRange, &range) ? range : nil
    }
}
