import AppKit
import Carbon.HIToolbox

/// Small window where the user picks the shortcut. On first run it also explains what the shortcut does.
@MainActor
final class ShortcutSettingsWindow: NSObject, NSWindowDelegate {
    /// Called after a shortcut is registered and saved.
    var onChange: ((HotKey) -> Void)?

    private enum Notice { case info, warning, error }

    private static let width: CGFloat = 460
    private static let textWidth: CGFloat = 412  // window width minus 24 pt on each side
    private static let accessibilitySettingsURL = URL(string: "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility")!

    private var window: NSWindow?
    private var firstRun = false
    private let stack = NSStackView()
    private let titleLabel = NSTextField(labelWithString: "")
    private let welcome = NSStackView()
    private let currentValue = NSTextField(labelWithString: "")
    private let recorder = ShortcutRecorderButton(frame: .zero)
    private let saveButton = NSButton(title: "Save", target: nil, action: nil)
    private let message = NSTextField(wrappingLabelWithString: "")
    private var chosen: HotKey?
    private var warnedKey: HotKey?  // the key whose warning was shown; the next Save on it goes ahead
    private var recording = false

    func show(firstRun: Bool) {
        let window = configure(firstRun: firstRun)
        window.center()
        window.makeKeyAndOrderFront(nil)
        NSApp.activate()
    }

    /// Fills the window without showing it. show() uses this; the settings check uses it to render the window.
    func configure(firstRun: Bool) -> NSWindow {
        let window = self.window ?? makeWindow()
        self.window = window
        self.firstRun = firstRun
        titleLabel.stringValue = firstRun ? "Welcome to Toksnip" : "Shortcut"
        welcome.isHidden = !firstRun
        choose(HotKey.load())
        setMessage("")
        return window
    }

    // MARK: - Window

    private func makeWindow() -> NSWindow {
        let window = NSWindow(
            contentRect: NSRect(x: 0, y: 0, width: Self.width, height: 300),
            styleMask: [.titled, .closable],
            backing: .buffered,
            defer: false
        )
        window.title = "Toksnip Shortcut"
        window.isReleasedWhenClosed = false
        window.delegate = self

        titleLabel.font = .systemFont(ofSize: 20, weight: .semibold)

        let intro = NSTextField(wrappingLabelWithString:
            "Toksnip shortens text in any app. Type a prompt, press your shortcut, and see the long and the short version side by side. For a long document, copy it and press your shortcut in the chat box instead of ⌘V. Nothing changes until you choose Replace or Copy.")
        let access = NSTextField(wrappingLabelWithString:
            "To let Toksnip read and replace what you typed, allow Toksnip under Privacy & Security → Accessibility. Without it, copy the text first, then press the shortcut.")
        access.textColor = .secondaryLabelColor
        fitWidth(intro)
        fitWidth(access)
        let openAccess = NSButton(title: "Open Accessibility Settings", target: self, action: #selector(openAccessibility))
        openAccess.bezelStyle = .rounded
        openAccess.setAccessibilityLabel("Open Accessibility Settings")
        welcome.setViews([intro, access, openAccess], in: .leading)
        welcome.orientation = .vertical
        welcome.alignment = .leading
        welcome.spacing = 10

        let currentName = NSTextField(labelWithString: "Current shortcut")
        currentName.textColor = .secondaryLabelColor
        currentValue.setAccessibilityLabel("Current shortcut")
        let current = NSStackView(views: [currentName, currentValue])
        current.spacing = 12

        let recorderName = NSTextField(labelWithString: "New shortcut")
        recorder.target = self
        recorder.action = #selector(recorderClicked)
        recorder.onKey = { [weak self] event in self?.handleKey(event) }
        recorder.onResign = { [weak self] in self?.stopRecording() }
        recorder.setAccessibilityLabel("New shortcut. Press your shortcut")
        recorder.setAccessibilityHelp("Click, or press Space, then press the keys you want. Press Escape to cancel.")
        recorder.widthAnchor.constraint(greaterThanOrEqualToConstant: 220).isActive = true
        let recorderRow = NSStackView(views: [recorderName, recorder])
        recorderRow.spacing = 12

        fitWidth(message)
        message.font = .systemFont(ofSize: 12)

        let suggest = NSButton(title: "Use Suggested (\(HotKey.suggested.display))", target: self, action: #selector(useSuggested))
        suggest.bezelStyle = .rounded
        suggest.setAccessibilityLabel("Use suggested shortcut \(HotKey.suggested.display)")
        saveButton.target = self
        saveButton.action = #selector(save)
        saveButton.bezelStyle = .rounded
        saveButton.keyEquivalent = "\r"
        saveButton.setAccessibilityLabel("Save shortcut")
        let buttons = NSStackView(views: [suggest, saveButton])
        buttons.spacing = 10

        // Nothing is focused on open, so no key press can start recording by accident.
        window.initialFirstResponder = suggest

        stack.setViews([titleLabel, welcome, current, recorderRow, message, buttons], in: .leading)
        stack.orientation = .vertical
        stack.alignment = .leading
        stack.spacing = 14
        stack.edgeInsets = NSEdgeInsets(top: 20, left: 24, bottom: 20, right: 24)
        stack.translatesAutoresizingMaskIntoConstraints = false

        let content = NSView()
        content.addSubview(stack)
        NSLayoutConstraint.activate([
            stack.leadingAnchor.constraint(equalTo: content.leadingAnchor),
            stack.trailingAnchor.constraint(equalTo: content.trailingAnchor),
            stack.topAnchor.constraint(equalTo: content.topAnchor),
            stack.bottomAnchor.constraint(equalTo: content.bottomAnchor),
        ])
        window.contentView = content
        fitWindow()
        return window
    }

    /// Wrapped text gets a fixed width, so it wraps inside the margins instead of running to the edge.
    private func fitWidth(_ label: NSTextField) {
        label.preferredMaxLayoutWidth = Self.textWidth
        label.setContentCompressionResistancePriority(.required, for: .vertical)
        label.widthAnchor.constraint(equalToConstant: Self.textWidth).isActive = true
    }

    /// Makes the window as tall as its contents, for example after a message appears.
    private func fitWindow() {
        guard let window, let content = window.contentView else { return }
        content.layoutSubtreeIfNeeded()
        window.setContentSize(NSSize(width: Self.width, height: stack.fittingSize.height))
    }

    func windowWillClose(_ notification: Notification) {
        stopRecording()
    }

    // MARK: - Recording

    @objc private func recorderClicked() {
        startRecording()
    }

    private func startRecording() {
        guard !recording else { return }
        recording = true
        HotKeyCenter.shared.suspend()
        recorder.isRecording = true
        setMessage("Press the keys you want. Press Escape to cancel.")
        window?.makeFirstResponder(recorder)
        refreshLabels()
    }

    private func stopRecording() {
        guard recording else { return }
        recording = false
        HotKeyCenter.shared.resume()
        recorder.isRecording = false
        refreshLabels()
    }

    private func handleKey(_ event: NSEvent) {
        if event.keyCode == UInt16(kVK_Escape), event.modifierFlags.intersection(.deviceIndependentFlagsMask).isEmpty {
            stopRecording()
            setMessage("")
            return
        }
        guard let key = HotKey(event: event) else {
            setMessage("Add ⌘, ⌃ or ⌥ to the key. Shift alone, or no modifier, would type into apps.", .error)
            return
        }
        if let problem = key.problem {
            setMessage(problem, .error)
            return
        }
        choose(key)
        stopRecording()
        setMessage("Press Save to use \(key.display).")
    }

    // MARK: - Buttons

    private func choose(_ key: HotKey?) {
        chosen = key
        warnedKey = nil
        saveButton.title = "Save"
        refreshLabels()
    }

    @objc private func useSuggested() {
        stopRecording()
        choose(HotKey.suggested)
        setMessage("Press Save to use \(HotKey.suggested.display).")
    }

    @objc private func save() {
        stopRecording()
        guard let key = chosen else {
            setMessage("Press a shortcut first.", .error)
            return
        }
        if let problem = key.problem {
            setMessage(problem, .error)
            return
        }
        if let warning = key.warning, warnedKey != key {
            // The first Save only shows the warning. The second Save on the same key goes ahead.
            warnedKey = key
            saveButton.title = "Use Anyway"
            setMessage(warning, .warning)
            return
        }
        guard HotKeyCenter.shared.register(key) else {
            setMessage("\(key.display) is already used by another app or by macOS. Pick another shortcut.", .error)
            return
        }
        key.save()
        onChange?(key)
        if firstRun {
            window?.close()
            return
        }
        warnedKey = nil
        saveButton.title = "Save"
        refreshLabels()
        setMessage("Saved")
    }

    @objc private func openAccessibility() {
        NSWorkspace.shared.open(Self.accessibilitySettingsURL)
    }

    // MARK: - Labels

    private func refreshLabels() {
        if recording {
            recorder.title = "Press your shortcut…"
        } else {
            recorder.title = chosen?.display ?? "Press your shortcut"
        }
        let current = HotKeyCenter.shared.registered ? HotKeyCenter.shared.current?.display : nil
        currentValue.stringValue = current ?? "None yet"
        recorder.setAccessibilityValue(chosen?.display ?? "none")
    }

    private func setMessage(_ text: String, _ notice: Notice = .info) {
        message.stringValue = text
        switch notice {
        case .info: message.textColor = .secondaryLabelColor
        case .warning: message.textColor = .systemOrange
        case .error: message.textColor = .systemRed
        }
        message.isHidden = text.isEmpty
        if notice != .info, !text.isEmpty {
            NSAccessibility.post(element: message, notification: .announcementRequested,
                                 userInfo: [.announcement: text, .priority: NSAccessibilityPriorityLevel.high.rawValue])
        }
        fitWindow()
    }
}

/// Button that records a shortcut while active. Keys are passed to `onKey` instead of the app's menus.
@MainActor
final class ShortcutRecorderButton: NSButton {
    var isRecording = false
    var onKey: ((NSEvent) -> Void)?
    var onResign: (() -> Void)?

    override init(frame frameRect: NSRect) {
        super.init(frame: frameRect)
        setButtonType(.momentaryPushIn)
        bezelStyle = .rounded
        font = .monospacedSystemFont(ofSize: 14, weight: .regular)
    }

    required init?(coder: NSCoder) {
        fatalError("Not used")
    }

    override func performKeyEquivalent(with event: NSEvent) -> Bool {
        guard isRecording else { return super.performKeyEquivalent(with: event) }
        onKey?(event)
        return true
    }

    override func keyDown(with event: NSEvent) {
        guard isRecording else { return super.keyDown(with: event) }
        onKey?(event)
    }

    override func resignFirstResponder() -> Bool {
        onResign?()
        return super.resignFirstResponder()
    }
}
