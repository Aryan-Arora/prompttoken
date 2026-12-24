import AppKit
import Carbon.HIToolbox

/// The global shortcut that starts Toksnip. Stored as a Carbon key code and Carbon modifier flags.
struct HotKey: Codable, Equatable {
    var keyCode: UInt32
    var modifiers: UInt32

    init(keyCode: UInt32, modifiers: UInt32) {
        self.keyCode = keyCode
        self.modifiers = modifiers
    }

    /// The shortcut offered on first launch.
    static let suggested = HotKey(keyCode: UInt32(kVK_ANSI_K), modifiers: UInt32(cmdKey | shiftKey))

    private static let defaultsKey = "ToksnipHotKey"
    /// Where the shortcut is saved. Tests replace this with a private defaults suite.
    nonisolated(unsafe) static var store: UserDefaults = .standard

    /// A key press becomes a shortcut only with ⌘, ⌃ or ⌥. Shift alone would type a capital letter.
    init?(event: NSEvent) {
        let modifiers = HotKey.carbonModifiers(event.modifierFlags.intersection(.deviceIndependentFlagsMask))
        guard modifiers & UInt32(cmdKey | controlKey | optionKey) != 0 else { return nil }
        self.init(keyCode: UInt32(event.keyCode), modifiers: modifiers)
    }

    static func load() -> HotKey? {
        guard let data = store.data(forKey: defaultsKey) else { return nil }
        return try? JSONDecoder().decode(HotKey.self, from: data)
    }

    func save() {
        guard let data = try? JSONEncoder().encode(self) else { return }
        HotKey.store.set(data, forKey: HotKey.defaultsKey)
    }

    /// Such as "⌘⇧K" or "⌘⌥Left Arrow". Modifiers in the order ⌘ ⇧ ⌥ ⌃.
    var display: String {
        var text = ""
        if modifiers & UInt32(cmdKey) != 0 { text += "⌘" }
        if modifiers & UInt32(shiftKey) != 0 { text += "⇧" }
        if modifiers & UInt32(optionKey) != 0 { text += "⌥" }
        if modifiers & UInt32(controlKey) != 0 { text += "⌃" }
        return text + HotKey.keyName(keyCode)
    }

    /// The key equivalent for the menu item that shows this shortcut. Empty when there is no simple key to show.
    var menuKeyEquivalent: String {
        switch keyCode {
        case UInt32(kVK_Space): return " "
        case UInt32(kVK_Return): return "\r"
        case UInt32(kVK_Tab): return "\t"
        case UInt32(kVK_Escape): return "\u{1b}"
        case UInt32(kVK_Delete): return "\u{8}"
        case UInt32(kVK_LeftArrow): return HotKey.functionKey(NSLeftArrowFunctionKey)
        case UInt32(kVK_RightArrow): return HotKey.functionKey(NSRightArrowFunctionKey)
        case UInt32(kVK_UpArrow): return HotKey.functionKey(NSUpArrowFunctionKey)
        case UInt32(kVK_DownArrow): return HotKey.functionKey(NSDownArrowFunctionKey)
        default:
            if HotKey.specialNames[keyCode] != nil { return "" }
            return HotKey.character(for: keyCode)?.lowercased() ?? ""
        }
    }

    var menuModifiers: NSEvent.ModifierFlags {
        var flags: NSEvent.ModifierFlags = []
        if modifiers & UInt32(cmdKey) != 0 { flags.insert(.command) }
        if modifiers & UInt32(shiftKey) != 0 { flags.insert(.shift) }
        if modifiers & UInt32(optionKey) != 0 { flags.insert(.option) }
        if modifiers & UInt32(controlKey) != 0 { flags.insert(.control) }
        return flags
    }

    /// Set for shortcuts that most apps need for everyday use. Toksnip refuses them.
    var problem: String? {
        guard modifiers == UInt32(cmdKey), let need = HotKey.reservedKeys[keyCode] else { return nil }
        return "\(display) is needed for \(need), so Toksnip cannot use it. Pick another shortcut."
    }

    /// A warning for shortcuts that take a common command away from other apps. The user can still save after confirming.
    /// Only plain ⌘ or ⌃ with a letter, number or punctuation key gets one.
    var warning: String? {
        guard problem == nil, HotKey.specialNames[keyCode] == nil, HotKey.character(for: keyCode) != nil else { return nil }
        if modifiers == UInt32(cmdKey) {
            let example = HotKey.commandExamples[keyCode].map { ", for example for \($0)" } ?? ""
            return "\(display) is used by many apps\(example). While Toksnip is open it will shorten text instead. Add ⇧, ⌥ or ⌃ to avoid this."
        }
        if modifiers == UInt32(controlKey) {
            return "\(display) is used by terminals and some other apps. While Toksnip is open it will shorten text instead. Add ⇧ or ⌥ to avoid this."
        }
        return nil
    }

    // MARK: - Names

    private static let commandExamples: [UInt32: String] = [
        UInt32(kVK_ANSI_B): "Bold",
        UInt32(kVK_ANSI_D): "Bookmark",
        UInt32(kVK_ANSI_F): "Find",
        UInt32(kVK_ANSI_I): "Italic",
        UInt32(kVK_ANSI_L): "the address bar",
        UInt32(kVK_ANSI_N): "New",
        UInt32(kVK_ANSI_O): "Open",
        UInt32(kVK_ANSI_P): "Print",
        UInt32(kVK_ANSI_R): "Reload",
        UInt32(kVK_ANSI_S): "Save",
        UInt32(kVK_ANSI_T): "New Tab",
        UInt32(kVK_ANSI_U): "Underline",
    ]

    private static let reservedKeys: [UInt32: String] = [
        UInt32(kVK_ANSI_A): "Select All",
        UInt32(kVK_ANSI_C): "Copy",
        UInt32(kVK_ANSI_V): "Paste",
        UInt32(kVK_ANSI_X): "Cut",
        UInt32(kVK_ANSI_Z): "Undo",
        UInt32(kVK_ANSI_Q): "Quit",
        UInt32(kVK_ANSI_W): "Close Window",
        UInt32(kVK_Tab): "switching apps",
        UInt32(kVK_Space): "Spotlight",
    ]

    private static let specialNames: [UInt32: String] = [
        UInt32(kVK_Space): "Space",
        UInt32(kVK_Return): "Return",
        UInt32(kVK_Tab): "Tab",
        UInt32(kVK_Delete): "Delete",
        UInt32(kVK_ForwardDelete): "Forward Delete",
        UInt32(kVK_Escape): "Escape",
        UInt32(kVK_Home): "Home",
        UInt32(kVK_End): "End",
        UInt32(kVK_PageUp): "Page Up",
        UInt32(kVK_PageDown): "Page Down",
        UInt32(kVK_LeftArrow): "Left Arrow",
        UInt32(kVK_RightArrow): "Right Arrow",
        UInt32(kVK_DownArrow): "Down Arrow",
        UInt32(kVK_UpArrow): "Up Arrow",
        UInt32(kVK_F1): "F1",
        UInt32(kVK_F2): "F2",
        UInt32(kVK_F3): "F3",
        UInt32(kVK_F4): "F4",
        UInt32(kVK_F5): "F5",
        UInt32(kVK_F6): "F6",
        UInt32(kVK_F7): "F7",
        UInt32(kVK_F8): "F8",
        UInt32(kVK_F9): "F9",
        UInt32(kVK_F10): "F10",
        UInt32(kVK_F11): "F11",
        UInt32(kVK_F12): "F12",
    ]

    private static func keyName(_ keyCode: UInt32) -> String {
        if let name = specialNames[keyCode] { return name }
        if let character = character(for: keyCode) { return character.uppercased() }
        return "Key \(keyCode)"
    }

    /// The character the current keyboard layout types for this key, with no modifiers.
    private static func character(for keyCode: UInt32) -> String? {
        guard let source = TISCopyCurrentKeyboardLayoutInputSource()?.takeRetainedValue(),
              let raw = TISGetInputSourceProperty(source, kTISPropertyUnicodeKeyLayoutData) else { return nil }
        let data = Unmanaged<CFData>.fromOpaque(raw).takeUnretainedValue()
        let layout = UnsafePointer<UCKeyboardLayout>(OpaquePointer(CFDataGetBytePtr(data)))
        var deadKeys: UInt32 = 0
        var length = 0
        var chars = [UniChar](repeating: 0, count: 4)
        let status = UCKeyTranslate(layout, UInt16(keyCode), UInt16(kUCKeyActionDisplay), 0,
                                    UInt32(LMGetKbdType()), OptionBits(kUCKeyTranslateNoDeadKeysBit),
                                    &deadKeys, chars.count, &length, &chars)
        guard status == noErr, length > 0 else { return nil }
        let text = String(utf16CodeUnits: chars, count: length)
        return text.unicodeScalars.allSatisfy({ $0.value > 32 }) ? text : nil
    }

    private static func functionKey(_ value: Int) -> String {
        String(Character(UnicodeScalar(UInt32(value)) ?? " "))
    }

    static func carbonModifiers(_ flags: NSEvent.ModifierFlags) -> UInt32 {
        var modifiers: UInt32 = 0
        if flags.contains(.command) { modifiers |= UInt32(cmdKey) }
        if flags.contains(.shift) { modifiers |= UInt32(shiftKey) }
        if flags.contains(.option) { modifiers |= UInt32(optionKey) }
        if flags.contains(.control) { modifiers |= UInt32(controlKey) }
        return modifiers
    }
}

/// Owns the one global shortcut. Carbon hot keys need no permission and work in every app.
@MainActor
final class HotKeyCenter {
    static let shared = HotKeyCenter()

    /// Called on the main thread when the shortcut is pressed.
    var action: (() -> Void)?
    /// The shortcut the user chose. It may be inactive while suspended or after a failed registration.
    private(set) var current: HotKey?
    /// True when the shortcut is held by the system right now.
    private(set) var registered = false

    private var hotKeyRef: EventHotKeyRef?
    private var handlerInstalled = false
    private var suspended = false
    private static let signature = OSType(0x544B_534E)  // "TKSN"

    private init() {}

    /// Makes `key` the shortcut. If the system refuses it, the previous shortcut is registered again and false is returned.
    /// While suspended, the key is only remembered and becomes active on resume().
    @discardableResult
    func register(_ key: HotKey) -> Bool {
        guard installHandlerIfNeeded() else { return false }
        if key == current, registered || suspended { return true }
        let previous = current
        releaseHotKey()
        if suspended {
            current = key
            return true
        }
        if let ref = registerCarbon(key) {
            hotKeyRef = ref
            registered = true
            current = key
            return true
        }
        current = previous
        if let previous, let ref = registerCarbon(previous) {
            hotKeyRef = ref
            registered = true
        }
        return false
    }

    /// Releases the shortcut so that the keys can be recorded without starting Toksnip.
    func suspend() {
        suspended = true
        releaseHotKey()
    }

    func resume() {
        suspended = false
        guard !registered, let current, let ref = registerCarbon(current) else { return }
        hotKeyRef = ref
        registered = true
    }

    fileprivate func fire() {
        guard registered else { return }
        action?()
    }

    private func installHandlerIfNeeded() -> Bool {
        if handlerInstalled { return true }
        var spec = EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed))
        handlerInstalled = InstallEventHandler(GetApplicationEventTarget(), hotKeyEventHandler, 1, &spec, nil, nil) == noErr
        return handlerInstalled
    }

    private func registerCarbon(_ key: HotKey) -> EventHotKeyRef? {
        var ref: EventHotKeyRef?
        let id = EventHotKeyID(signature: Self.signature, id: 1)
        let status = RegisterEventHotKey(key.keyCode, key.modifiers, id, GetApplicationEventTarget(), 0, &ref)
        return status == noErr ? ref : nil
    }

    private func releaseHotKey() {
        if let hotKeyRef { UnregisterEventHotKey(hotKeyRef) }
        hotKeyRef = nil
        registered = false
    }
}

private let hotKeyEventHandler: EventHandlerUPP = { _, _, _ in
    Task { @MainActor in HotKeyCenter.shared.fire() }
    return noErr
}
