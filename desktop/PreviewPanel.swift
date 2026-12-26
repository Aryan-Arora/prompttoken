import AppKit

struct PreviewContent {
    let original: String
    let compressed: String
    let before: Int
    let after: Int
    /// Where the long text came from.
    var source = Source.selection
    /// The parts of the long text that the short one leaves out.
    var removed: [NSRange] = []
    /// Numbers, names and rules among those parts.
    var lost = 0
    /// True when the clipboard holds another long text the user can switch to.
    var offersClipboard = false

    enum Source { case selection, textBox, clipboard }
}

enum PreviewChoice {
    case replace
    case copy
    case cancel
    /// Shorten the text on the clipboard instead.
    case clipboard
}

/// Shows the original and the shortened text side by side before anything in the user's document changes.
/// The panel never activates Toksnip, so the app the user was typing in stays frontmost
/// and can receive a paste after the user chooses.
@MainActor
final class PreviewPanel: NSObject, NSWindowDelegate {
    /// Called when the user presses Esc while "Shortening…" is showing.
    var onLoadingCancelled: (() -> Void)?

    /// Where Copy puts the text. Tests replace it so the real clipboard is not touched.
    var pasteboard: NSPasteboard = .general

    /// A panel that can take keyboard focus without activating the app.
    final class KeyWindow: NSPanel {
        var keyHandler: ((Key) -> Bool)?

        override var canBecomeKey: Bool { true }
        override var canBecomeMain: Bool { false }

        override func sendEvent(_ event: NSEvent) {
            // Read here, before any text view or button, so the keys work the same everywhere in the panel.
            if let key = Key(event), keyHandler?(key) == true { return }
            super.sendEvent(event)
        }
    }

    /// The small notice from showMessage(). It never takes focus.
    final class NoticeWindow: NSPanel {
        override var canBecomeKey: Bool { false }
        override var canBecomeMain: Bool { false }
    }

    enum Key: Equatable {
        case escape, returnKey, copy, keep, tab

        init?(_ event: NSEvent) {
            guard event.type == .keyDown else { return nil }
            let flags = event.modifierFlags.intersection(.deviceIndependentFlagsMask)
            if event.keyCode == 53, flags.isEmpty {
                self = .escape
            } else if (event.keyCode == 36 || event.keyCode == 76), flags.isEmpty {
                self = .returnKey
            } else if flags == .command, event.charactersIgnoringModifiers == "c" {
                self = .copy
            } else if flags.isEmpty, event.charactersIgnoringModifiers == "k" {
                self = .keep
            } else if event.keyCode == 48, flags.isEmpty {
                self = .tab
            } else {
                return nil
            }
        }
    }

    private enum Mode { case hidden, loading, result }

    private static let width: CGFloat = 860
    private static let columnGap: CGFloat = 16
    private static let columnWidth = (width - 40 - columnGap) / 2
    private var mode = Mode.hidden
    private var continuation: CheckedContinuation<PreviewChoice, Never>?
    private var canReplace = false
    private var offersClipboard = false
    private var compressedText = ""
    private var noticeTask: Task<Void, Never>?
    /// The app the user was in when the preview opened. Focus goes back to it before show() returns.
    private var previousApp: NSRunningApplication?
    /// Counts show() and showLoading() calls, so an earlier show() does not hand focus back over a newer one.
    private var showGeneration = 0

    let window = KeyWindow(contentRect: NSRect(x: 0, y: 0, width: 860, height: 300),
                           styleMask: [.borderless, .nonactivatingPanel],
                           backing: .buffered, defer: true)
    private let notice = NoticeWindow(contentRect: NSRect(x: 0, y: 0, width: 420, height: 40),
                                      styleMask: [.borderless, .nonactivatingPanel],
                                      backing: .buffered, defer: true)
    private let root = NSVisualEffectView()
    private let resultStack = NSStackView()
    private let loadingStack = NSStackView()
    private let spinner = NSProgressIndicator()
    private let loadingLabel = NSTextField(labelWithString: "Shortening…")
    private let headline = NSTextField(labelWithString: "")
    private let summary = NSTextField(labelWithString: "")
    private let compressedScroll = NSScrollView()
    private let compressedView = NSTextView()
    private let originalScroll = NSScrollView()
    private let originalView = NSTextView()
    private let originalTitle = NSTextField(labelWithString: "")
    private let compressedTitle = NSTextField(labelWithString: "")
    private let hint = NSTextField(wrappingLabelWithString: "")
    private let replaceButton = NSButton(title: "Use Short  ↩", target: nil, action: nil)
    private let copyButton = NSButton(title: "Copy Short  ⌘C", target: nil, action: nil)
    private let cancelButton = NSButton(title: "Keep Long  K", target: nil, action: nil)
    private let clipboardButton = NSButton(title: "Clipboard Instead  ⇥", target: nil, action: nil)
    private let noticeBox = NSVisualEffectView()
    private let noticeLabel = NSTextField(wrappingLabelWithString: "")

    override init() {
        super.init()
        buildWindow()
        buildNotice()
    }

    // MARK: - Public API

    /// Shows the preview and waits for the user's choice. Resumes exactly once: on a button,
    /// a key, a close, a close() call, or another show() call (which ends this one with .cancel).
    /// Losing focus is not a choice.
    ///
    /// Note: on macOS 27 (Darwin 27.2) making this panel key also makes Toksnip the active app,
    /// so while the preview is open the user's app is not frontmost. Focus is handed back to the
    /// previous app before this returns, so a paste goes to that app.
    func show(_ content: PreviewContent, canReplace: Bool) async -> PreviewChoice {
        showGeneration += 1
        let generation = showGeneration
        rememberFrontmostApp()
        let choice = await withCheckedContinuation { continuation in
            finish(.cancel)
            self.continuation = continuation
            self.canReplace = canReplace
            compressedText = content.compressed
            fill(content)
            mode = .result
            loadingStack.isHidden = true
            if resultStack.superview == nil {
                resultStack.frame = root.bounds
                root.addSubview(resultStack)
            }
            fitResult()
            // After the layout: before it, a long text would open at its end.
            for view in [originalView, compressedView] { view.scroll(.zero) }
            window.makeKeyAndOrderFront(nil)
            _ = window.makeFirstResponder(compressedView)
        }
        if generation == showGeneration, let target = restorePreviousApp() {
            await waitUntilFrontmost(target)
        }
        return choice
    }

    /// Shows "Shortening…" with a spinner. Esc hides it and calls onLoadingCancelled.
    func showLoading() {
        showGeneration += 1
        finish(.cancel)
        rememberFrontmostApp()
        mode = .loading
        noticeTask?.cancel()
        notice.orderOut(nil)
        // Detached while loading: a hidden stack still sizes the window through its constraints.
        resultStack.removeFromSuperview()
        loadingStack.isHidden = false
        spinner.startAnimation(nil)
        let size = NSSize(width: 300, height: 90)
        placeWindow(size)
        let content = loadingStack.fittingSize
        loadingStack.frame = NSRect(x: (size.width - content.width) / 2, y: (size.height - content.height) / 2,
                                    width: content.width, height: content.height)
        window.makeKeyAndOrderFront(nil)
    }

    /// A short notice that hides itself. It does not take keyboard focus.
    func showMessage(_ text: String, seconds: TimeInterval) {
        noticeLabel.stringValue = text
        let width: CGFloat = 420
        let height = noticeLabel.sizeThatFits(NSSize(width: width - 28, height: 400)).height + 20
        let visible = visibleFrame()
        var y = visible.maxY - height - 40
        if window.isVisible { y = window.frame.minY - height - 12 }
        notice.setFrame(NSRect(x: visible.midX - width / 2, y: y, width: width, height: height), display: true)
        notice.orderFrontRegardless()
        NSAccessibility.post(element: noticeLabel, notification: .announcementRequested,
                             userInfo: [.announcement: text])
        noticeTask?.cancel()
        noticeTask = Task { [weak self] in
            try? await Task.sleep(nanoseconds: UInt64(max(0, seconds) * 1_000_000_000))
            guard !Task.isCancelled else { return }
            self?.notice.orderOut(nil)
        }
    }

    /// Hides the preview. A pending show() returns .cancel.
    func close() {
        finish(.cancel)
        _ = restorePreviousApp()
        noticeTask?.cancel()
        notice.orderOut(nil)
    }

    func windowWillClose(_ notification: Notification) {
        finish(.cancel)
    }

    // MARK: - Choices and keys

    private func finish(_ choice: PreviewChoice) {
        hide()
        guard let continuation else { return }
        self.continuation = nil
        continuation.resume(returning: choice)
    }

    private func hide() {
        spinner.stopAnimation(nil)
        window.orderOut(nil)
        mode = .hidden
    }

    private func rememberFrontmostApp() {
        guard previousApp == nil, let front = NSWorkspace.shared.frontmostApplication,
              front.processIdentifier != getpid() else { return }
        previousApp = front
    }

    /// Activates the app the user was in. Returns that app, or nil if there was nothing to hand back.
    private func restorePreviousApp() -> NSRunningApplication? {
        guard let app = previousApp else { return nil }
        previousApp = nil
        guard NSWorkspace.shared.frontmostApplication?.processIdentifier != app.processIdentifier else { return nil }
        app.activate()
        return app
    }

    /// Waits briefly until the window server reports the app as frontmost (at most 0.5 s).
    private func waitUntilFrontmost(_ app: NSRunningApplication) async {
        for _ in 0..<50 {
            if NSWorkspace.shared.frontmostApplication?.processIdentifier == app.processIdentifier { return }
            try? await Task.sleep(nanoseconds: 10_000_000)
        }
    }

    private func copyAndFinish() {
        pasteboard.clearContents()
        pasteboard.setString(compressedText, forType: .string)
        finish(.copy)
    }

    private func handle(_ key: Key) -> Bool {
        switch mode {
        case .hidden:
            return false
        case .loading:
            guard key == .escape else { return false }
            hide()
            _ = restorePreviousApp()
            onLoadingCancelled?()
            return true
        case .result:
            switch key {
            case .escape, .keep:
                finish(.cancel)
            case .tab:
                guard offersClipboard else { return false }
                finish(.clipboard)
            case .returnKey:
                if canReplace { finish(.replace) } else { copyAndFinish() }
            case .copy:
                copyAndFinish()
            }
            return true
        }
    }

    @objc private func replaceTapped() { finish(.replace) }
    @objc private func copyTapped() { copyAndFinish() }
    @objc private func clipboardTapped() { finish(.clipboard) }
    @objc private func cancelTapped() { finish(.cancel) }

    // MARK: - Content

    private func fill(_ content: PreviewContent) {
        let saved = content.before - content.after
        let percent = content.before > 0
            ? max(0, Int((Double(saved) / Double(content.before) * 100).rounded()))
            : 0
        headline.stringValue = "\(percent)% shorter"
        summary.stringValue = "\(content.before.formatted()) → \(content.after.formatted()) tokens. Nothing has been sent or changed yet."
        let source: String
        switch content.source {
        case .selection: source = "Long"
        case .textBox: source = "Long: the whole text box"
        case .clipboard: source = "Long: from your clipboard"
        }
        originalTitle.stringValue = content.removed.isEmpty ? source : "\(source) (red is left out)"
        compressedTitle.stringValue = "Short"
        compressedView.string = content.compressed
        originalView.string = content.original
        mark(content.removed)

        offersClipboard = content.offersClipboard
        clipboardButton.isHidden = !content.offersClipboard
        replaceButton.isHidden = !canReplace
        let action: String
        switch content.source {
        case .selection: action = "Replaces the text you selected."
        case .textBox: action = "Replaces everything in the text box you were typing in."
        case .clipboard: action = "Pastes the short text where you were typing."
        }
        replaceButton.toolTip = action
        replaceButton.setAccessibilityLabel("Use Short, Return key. \(action)")
        var notes: [String] = []
        if content.lost > 0 { notes.append("The short one leaves out \(content.lost.formatted()) numbers, names or rules. Check the red parts.") }
        if content.source == .clipboard, canReplace {
            notes.append("Return pastes the short text where you were typing. If you already pasted the long one, remove it first.")
        }
        if !canReplace { notes.append("Use Short needs the Accessibility permission and does not work in terminals.") }
        hint.stringValue = notes.joined(separator: " ")
        hint.isHidden = notes.isEmpty
        copyButton.keyEquivalent = canReplace ? "c" : "\r"
        copyButton.keyEquivalentModifierMask = canReplace ? .command : []
    }

    /// Red and struck through, so the marks do not depend on colour alone.
    private func mark(_ removed: [NSRange]) {
        guard let storage = originalView.textStorage else { return }
        let all = NSRange(location: 0, length: storage.length)
        storage.beginEditing()
        storage.setAttributes([.font: NSFont.systemFont(ofSize: 14), .foregroundColor: NSColor.labelColor], range: all)
        for range in removed where NSMaxRange(range) <= all.length {
            storage.addAttributes([.foregroundColor: NSColor.systemRed,
                                   .strikethroughStyle: NSUnderlineStyle.single.rawValue], range: range)
        }
        storage.endEditing()
    }

    // MARK: - Layout

    private func fitResult() {
        window.setContentSize(NSSize(width: Self.width, height: 600))
        root.layoutSubtreeIfNeeded()
        placeWindow(NSSize(width: Self.width, height: resultStack.fittingSize.height))
    }

    /// Top centre of the screen that has the mouse pointer.
    private func placeWindow(_ size: NSSize) {
        let visible = visibleFrame()
        window.setFrame(NSRect(x: visible.midX - size.width / 2,
                               y: visible.maxY - size.height - 40,
                               width: size.width, height: size.height),
                        display: true)
    }

    private func visibleFrame() -> NSRect {
        let mouse = NSEvent.mouseLocation
        let screen = NSScreen.screens.first { NSMouseInRect(mouse, $0.frame, false) } ?? NSScreen.main
        return screen?.visibleFrame ?? NSRect(x: 0, y: 0, width: 1280, height: 800)
    }

    private func buildWindow() {
        window.level = .statusBar
        window.isOpaque = false
        window.backgroundColor = .clear
        window.hasShadow = true
        window.hidesOnDeactivate = false
        window.isReleasedWhenClosed = false
        window.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]
        window.setAccessibilityLabel("Toksnip preview")
        window.delegate = self
        window.keyHandler = { [weak self] key in self?.handle(key) ?? false }
        window.contentView = root

        root.material = .popover
        root.blendingMode = .behindWindow
        root.state = .active
        root.wantsLayer = true
        root.layer?.cornerRadius = 12
        root.layer?.masksToBounds = true

        headline.font = .systemFont(ofSize: 24, weight: .semibold)
        headline.textColor = .labelColor
        headline.alignment = .left
        summary.font = .systemFont(ofSize: 14)
        summary.textColor = .secondaryLabelColor
        summary.alignment = .left

        configureScroll(compressedScroll, textView: compressedView, fontSize: 14, height: 260,
                        label: "Compressed text")
        configureScroll(originalScroll, textView: originalView, fontSize: 14, height: 260,
                        label: "Original text")
        for title in [originalTitle, compressedTitle] {
            title.font = .systemFont(ofSize: 13, weight: .medium)
            title.textColor = .secondaryLabelColor
        }

        hint.font = .systemFont(ofSize: 12)
        hint.textColor = .secondaryLabelColor
        hint.alignment = .left
        hint.preferredMaxLayoutWidth = Self.width - 40
        hint.isHidden = true

        replaceButton.bezelStyle = .rounded
        replaceButton.keyEquivalent = "\r"
        replaceButton.target = self
        replaceButton.action = #selector(replaceTapped)
        replaceButton.identifier = NSUserInterfaceItemIdentifier("replace")

        copyButton.bezelStyle = .rounded
        copyButton.keyEquivalent = "c"
        copyButton.keyEquivalentModifierMask = .command
        copyButton.target = self
        copyButton.action = #selector(copyTapped)
        copyButton.identifier = NSUserInterfaceItemIdentifier("copy")
        copyButton.toolTip = "Copies the whole compressed text, even if part of it is selected."
        copyButton.setAccessibilityLabel("Copy, Command C")

        cancelButton.bezelStyle = .rounded
        cancelButton.keyEquivalent = "\u{1b}"
        cancelButton.target = self
        cancelButton.action = #selector(cancelTapped)
        cancelButton.identifier = NSUserInterfaceItemIdentifier("cancel")
        cancelButton.setAccessibilityLabel("Keep Long, K key")

        let spacer = NSView()
        spacer.setContentHuggingPriority(.defaultLow, for: .horizontal)
        clipboardButton.bezelStyle = .rounded
        clipboardButton.target = self
        clipboardButton.action = #selector(clipboardTapped)
        clipboardButton.identifier = NSUserInterfaceItemIdentifier("clipboard")
        clipboardButton.toolTip = "Shortens the text you copied, ready to paste where you are typing."
        clipboardButton.setAccessibilityLabel("Use the clipboard instead, Tab key")

        let buttonRow = NSStackView(views: [clipboardButton, spacer, cancelButton, copyButton, replaceButton])
        buttonRow.orientation = .horizontal
        buttonRow.spacing = 10

        resultStack.orientation = .vertical
        resultStack.alignment = .leading
        resultStack.spacing = 10
        resultStack.edgeInsets = NSEdgeInsets(top: 20, left: 20, bottom: 18, right: 20)
        let columns = NSStackView(views: [column(originalTitle, originalScroll), column(compressedTitle, compressedScroll)])
        columns.orientation = .horizontal
        columns.alignment = .top
        columns.spacing = Self.columnGap

        // The panel width is fixed, so each row gets the content width directly.
        for view in [headline, summary, columns, hint, buttonRow] {
            resultStack.addArrangedSubview(view)
            if view !== headline && view !== summary {
                view.widthAnchor.constraint(equalToConstant: Self.width - 40).isActive = true
            }
        }

        spinner.style = .spinning
        spinner.isIndeterminate = true
        spinner.controlSize = .regular
        spinner.isDisplayedWhenStopped = false
        spinner.setAccessibilityLabel("Working")
        loadingLabel.font = .systemFont(ofSize: 15, weight: .medium)
        loadingStack.orientation = .horizontal
        loadingStack.spacing = 12
        loadingStack.edgeInsets = NSEdgeInsets(top: 20, left: 24, bottom: 20, right: 24)
        loadingStack.addArrangedSubview(spinner)
        loadingStack.addArrangedSubview(loadingLabel)
        loadingStack.isHidden = true

        // Frame-based, not Auto Layout: a hidden stack's constraints would otherwise resize the window.
        resultStack.frame = NSRect(x: 0, y: 0, width: Self.width, height: 300)
        resultStack.autoresizingMask = [.width, .height]
        loadingStack.autoresizingMask = [.minXMargin, .maxXMargin, .minYMargin, .maxYMargin]
        loadingStack.isHidden = true
        root.addSubview(loadingStack)
    }

    /// A title above a text, half the panel wide.
    private func column(_ title: NSTextField, _ scroll: NSScrollView) -> NSStackView {
        let stack = NSStackView(views: [title, scroll])
        stack.orientation = .vertical
        stack.alignment = .leading
        stack.spacing = 6
        scroll.widthAnchor.constraint(equalToConstant: Self.columnWidth).isActive = true
        return stack
    }

    private func configureScroll(_ scroll: NSScrollView, textView: NSTextView, fontSize: CGFloat,
                                 height: CGFloat, label: String) {
        scroll.translatesAutoresizingMaskIntoConstraints = false
        scroll.heightAnchor.constraint(equalToConstant: height).isActive = true
        scroll.hasVerticalScroller = true
        scroll.borderType = .bezelBorder
        scroll.drawsBackground = true
        scroll.documentView = textView

        textView.isEditable = false
        textView.isSelectable = true
        textView.isRichText = false
        textView.font = .systemFont(ofSize: fontSize)
        textView.textColor = .labelColor
        textView.backgroundColor = .textBackgroundColor
        textView.textContainerInset = NSSize(width: 12, height: 10)
        textView.isVerticallyResizable = true
        textView.isHorizontallyResizable = false
        textView.autoresizingMask = [.width]
        textView.minSize = NSSize(width: 0, height: 0)
        textView.maxSize = NSSize(width: CGFloat.greatestFiniteMagnitude, height: CGFloat.greatestFiniteMagnitude)
        textView.textContainer?.widthTracksTextView = true
        textView.textContainer?.containerSize = NSSize(width: Self.columnWidth, height: CGFloat.greatestFiniteMagnitude)
        // Long texts (200,000 characters) lay out only the visible part.
        textView.layoutManager?.allowsNonContiguousLayout = true
        textView.setAccessibilityLabel(label)
    }

    private func buildNotice() {
        notice.level = .statusBar
        notice.isOpaque = false
        notice.backgroundColor = .clear
        notice.hasShadow = true
        notice.hidesOnDeactivate = false
        notice.isReleasedWhenClosed = false
        notice.ignoresMouseEvents = true
        notice.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]

        noticeBox.material = .hudWindow
        noticeBox.blendingMode = .behindWindow
        noticeBox.state = .active
        noticeBox.wantsLayer = true
        noticeBox.layer?.cornerRadius = 10
        noticeBox.layer?.masksToBounds = true

        noticeLabel.font = .systemFont(ofSize: 13, weight: .medium)
        noticeLabel.textColor = .labelColor
        noticeLabel.preferredMaxLayoutWidth = 420 - 28
        noticeLabel.translatesAutoresizingMaskIntoConstraints = false
        noticeBox.addSubview(noticeLabel)
        NSLayoutConstraint.activate([
            noticeLabel.leadingAnchor.constraint(equalTo: noticeBox.leadingAnchor, constant: 14),
            noticeLabel.trailingAnchor.constraint(equalTo: noticeBox.trailingAnchor, constant: -14),
            noticeLabel.topAnchor.constraint(equalTo: noticeBox.topAnchor, constant: 10),
            noticeLabel.bottomAnchor.constraint(equalTo: noticeBox.bottomAnchor, constant: -10),
        ])
        notice.contentView = noticeBox
    }
}
