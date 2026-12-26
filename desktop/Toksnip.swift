import AppKit
import Darwin
import WebKit

@main
enum Toksnip {
    @MainActor
    static func main() {
        let app = NSApplication.shared
        let delegate = ToksnipApp()
        app.delegate = delegate
        app.setActivationPolicy(.regular)
        withExtendedLifetime(delegate) { app.run() }
    }
}

@MainActor
private final class ToksnipApp: NSObject, NSApplicationDelegate, NSMenuDelegate, WKNavigationDelegate, WKUIDelegate, WKScriptMessageHandler {
    private let canvas = NSColor(srgbRed: 17 / 255, green: 17 / 255, blue: 18 / 255, alpha: 1)
    private let launchKey = UUID().uuidString + UUID().uuidString
    private let configuration = WKWebViewConfiguration()
    private let statusTitle = NSTextField(labelWithString: "")
    private let statusDetail = NSTextField(wrappingLabelWithString: "")
    private let progress = NSProgressIndicator()
    private let retry = NSButton(title: "Try Again", target: nil, action: nil)

    private var window: NSWindow!
    private var webView: WKWebView!
    private var statusView: NSStackView!
    private var backend: Process?
    private var output: FileHandle?
    private var outputBuffer = Data()
    private var launchTimer: Timer?
    private var stopTimer: Timer?
    private var localURL: URL?
    private let shortcut = CompressShortcut()
    private let settings = ShortcutSettingsWindow()
    private var shortcutItems: [NSMenuItem] = []
    private var statusItem: NSStatusItem?
    private let todayItem = NSMenuItem(title: "Nothing saved yet today", action: nil, keyEquivalent: "")
    private var todayTimer: Timer?
    private let account = AccountConnection()
    private var stopping = false
    private var quitting = false

    func applicationDidFinishLaunching(_ notification: Notification) {
        NSApp.appearance = NSAppearance(named: .darkAqua)
        buildMenus()
        buildWindow()
        shortcut.endpoint = { [weak self] in
            guard let self, let url = self.localURL else { return nil }
            return (url, self.launchKey)
        }
        shortcut.onUsed = { [weak self] in self?.refreshToday() }
        buildStatusItem()
        // Claude Code and Cursor add to the same counts, so read them again now and then.
        todayTimer = Timer.scheduledTimer(withTimeInterval: 30, repeats: true) { [weak self] _ in
            Task { @MainActor in self?.refreshToday() }
        }
        HotKeyCenter.shared.action = { [weak self] in self?.shortcut.run() }
        settings.onChange = { [weak self] key in self?.adoptShortcut(key) }
        NSApp.activate()
        startBackend()
        if let saved = HotKey.load() {
            if !HotKeyCenter.shared.register(saved) {
                DispatchQueue.main.async { [weak self] in self?.warnShortcutUnavailable(saved) }
            }
        } else {
            settings.show(firstRun: true)
        }
        refreshShortcutLabels()
    }

    // The shortcut keeps working after the window is closed; quit from the menu bar icon.
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool {
        false
    }

    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        if !flag { showWindow() }
        return true
    }

    @objc private func showWindow() {
        window.makeKeyAndOrderFront(nil)
        NSApp.activate()
    }

    @objc private func compressSelection() { shortcut.run() }

    @objc private func changeShortcut() { settings.show(firstRun: false) }

    @objc private func explainShortcut() {
        let key = HotKeyCenter.shared.current?.display ?? "the shortcut"
        let alert = NSAlert()
        alert.messageText = "Shorten text anywhere with \(key)"
        let access = CompressShortcut.hasAccessibility
            ? "Type in any app and press \(key). Toksnip takes the text box you are typing in and shows the long and the short version side by side. Return uses the short one, K keeps the long one, ⌘C copies the short one.\n\nFor a long document, copy it, click in the chat box and press \(key) instead of ⌘V. In a document you are editing, select the part you want first. ⌘Z undoes a replace in most apps."
            : "Toksnip does not have the Accessibility permission, so it cannot read or replace selected text. Copy text, press \(key), then choose Copy in the preview and paste. To replace selected text directly, allow Toksnip in System Settings → Privacy & Security → Accessibility."
        alert.informativeText = access + "\n\nTerminals, including Claude Code, cannot have text replaced. Select it, use Copy there, then paste.\n\nThe text is shortened by Toksnip on this Mac; it is not sent anywhere."
        alert.runModal()
    }

    /// Called after the settings window has registered and saved a new shortcut.
    private func adoptShortcut(_ key: HotKey) {
        refreshShortcutLabels()
    }

    private func warnShortcutUnavailable(_ key: HotKey) {
        let alert = NSAlert()
        alert.messageText = "Toksnip could not register \(key.display)"
        alert.informativeText = "Another app may be using \(key.display), so the shortcut is off. From the Toksnip menu bar icon, choose Change Shortcut… to pick another one."
        alert.runModal()
    }

    private func refreshShortcutLabels() {
        let name = HotKeyCenter.shared.current?.display ?? "not set"
        for item in shortcutItems { item.title = "Shorten Selection (\(name))" }
    }

    private func buildStatusItem() {
        let item = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        item.button?.image = NSImage(systemSymbolName: "scissors", accessibilityDescription: "Toksnip")
        item.button?.imagePosition = .imageLeading
        let menu = NSMenu()
        menu.delegate = self
        todayItem.isEnabled = false
        menu.addItem(todayItem)
        let stats = NSMenuItem(title: "Open Stats", action: #selector(openStats), keyEquivalent: "")
        stats.target = self
        menu.addItem(stats)
        menu.addItem(.separator())
        let compress = NSMenuItem(title: "Shorten Selection", action: #selector(compressSelection), keyEquivalent: "")
        compress.target = self
        menu.addItem(compress)
        shortcutItems.append(compress)
        let change = NSMenuItem(title: "Change Shortcut…", action: #selector(changeShortcut), keyEquivalent: "")
        change.target = self
        menu.addItem(change)
        let help = NSMenuItem(title: "How the Shortcut Works…", action: #selector(explainShortcut), keyEquivalent: "")
        help.target = self
        menu.addItem(help)
        menu.addItem(.separator())
        let open = NSMenuItem(title: "Open Toksnip", action: #selector(showWindow), keyEquivalent: "")
        open.target = self
        menu.addItem(open)
        menu.addItem(.separator())
        menu.addItem(NSMenuItem(title: "Quit Toksnip", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q"))
        item.menu = menu
        statusItem = item
    }

    // MARK: - Today's total

    private struct Today: Decodable {
        let runs: Int
        let saved: Int
        let menu_bar: Bool
    }

    func menuWillOpen(_ menu: NSMenu) { refreshToday() }

    /// Messages from the app's own pages: counts or switches changed, or a sign-in button was pressed.
    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        guard message.frameInfo.isMainFrame, let url = message.frameInfo.request.url, isLocal(url) else { return }
        switch message.body as? String {
        case "stats-changed": refreshToday()
        case "sign-in": signIn()
        case "signed-out": AccountConnection.forget()  // the page has already ended the key
        default: break
        }
    }

    // MARK: - Account

    private func signIn() {
        account.signIn { [weak self] outcome in
            guard let self else { return }
            switch outcome {
            case .connected(let credentials):
                AccountConnection.save(credentials)
                self.handOver(credentials)
                self.showWindow()
            case .cancelled:
                break
            case .failed(let message):
                let alert = NSAlert()
                alert.messageText = "Toksnip is not signed in"
                alert.informativeText = message
                alert.runModal()
            }
        }
    }

    /// Gives the key to the local service, which reads the account's totals with it, then refreshes the page.
    private func handOver(_ credentials: AccountConnection.Credentials) {
        guard let localURL else { return }
        var request = URLRequest(url: localURL.appendingPathComponent("local/account"), timeoutInterval: 10)
        request.httpMethod = "PUT"
        request.httpShouldHandleCookies = false
        request.setValue("toksnip_session=\(launchKey)", forHTTPHeaderField: "Cookie")
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try? JSONEncoder().encode(credentials)
        Task { @MainActor [weak self] in
            _ = try? await URLSession.shared.data(for: request)
            self?.webView.evaluateJavaScript("window.dispatchEvent(new Event('focus'))", completionHandler: nil)
        }
    }

    @objc private func openStats() {
        showWindow()
        goHome()
    }

    private func refreshToday() {
        guard let localURL else {
            showToday(nil)
            return
        }
        var request = URLRequest(url: localURL.appendingPathComponent("local/today"), timeoutInterval: 5)
        request.httpShouldHandleCookies = false
        request.setValue("toksnip_session=\(launchKey)", forHTTPHeaderField: "Cookie")
        Task { @MainActor [weak self] in
            var today: Today?
            if let (data, response) = try? await URLSession.shared.data(for: request),
               (response as? HTTPURLResponse)?.statusCode == 200 {
                today = try? JSONDecoder().decode(Today.self, from: data)
            }
            self?.showToday(today)
        }
    }

    private func showToday(_ today: Today?) {
        guard let today else {
            statusItem?.button?.title = ""
            todayItem.title = "Today’s total is not available"
            return
        }
        statusItem?.button?.title = today.menu_bar && today.saved > 0
            ? " " + today.saved.formatted(.number.notation(.compactName)) : ""
        todayItem.title = today.saved > 0 ? "\(today.saved.formatted()) tokens saved today" : "Nothing saved yet today"
    }

    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        if quitting { return .terminateLater }
        guard backend?.isRunning == true else { return .terminateNow }
        quitting = true
        stopBackend()
        return .terminateLater
    }

    private func buildWindow() {
        let size = NSSize(width: 1240, height: 820)
        window = NSWindow(
            contentRect: NSRect(origin: .zero, size: size),
            styleMask: [.titled, .closable, .miniaturizable, .resizable],
            backing: .buffered,
            defer: false
        )
        window.title = "Toksnip"
        window.contentMinSize = NSSize(width: 420, height: 540)
        window.isReleasedWhenClosed = false
        window.backgroundColor = canvas

        let container = NSView()
        container.wantsLayer = true
        container.layer?.backgroundColor = canvas.cgColor
        window.contentView = container

        configuration.websiteDataStore = .nonPersistent()
        configuration.userContentController.add(self, name: "toksnip")
        webView = WKWebView(frame: .zero, configuration: configuration)
        webView.translatesAutoresizingMaskIntoConstraints = false
        webView.underPageBackgroundColor = canvas
        webView.navigationDelegate = self
        webView.uiDelegate = self
        webView.allowsBackForwardNavigationGestures = true
        container.addSubview(webView)

        statusTitle.font = .systemFont(ofSize: 27, weight: .semibold)
        statusDetail.font = .systemFont(ofSize: 14)
        statusDetail.textColor = .secondaryLabelColor
        statusDetail.alignment = .center
        statusDetail.maximumNumberOfLines = 0
        progress.style = .spinning
        progress.controlSize = .small
        progress.setAccessibilityLabel("Loading")
        retry.bezelStyle = .rounded
        retry.target = self
        retry.action = #selector(reloadWorkspace)

        statusView = NSStackView(views: [statusTitle, statusDetail, progress, retry])
        statusView.orientation = .vertical
        statusView.alignment = .centerX
        statusView.spacing = 12
        statusView.translatesAutoresizingMaskIntoConstraints = false
        container.addSubview(statusView)

        NSLayoutConstraint.activate([
            webView.leadingAnchor.constraint(equalTo: container.leadingAnchor),
            webView.trailingAnchor.constraint(equalTo: container.trailingAnchor),
            webView.topAnchor.constraint(equalTo: container.topAnchor),
            webView.bottomAnchor.constraint(equalTo: container.bottomAnchor),
            statusView.centerXAnchor.constraint(equalTo: container.centerXAnchor),
            statusView.centerYAnchor.constraint(equalTo: container.centerYAnchor),
            statusView.leadingAnchor.constraint(greaterThanOrEqualTo: container.leadingAnchor, constant: 30),
            statusView.trailingAnchor.constraint(lessThanOrEqualTo: container.trailingAnchor, constant: -30),
            statusDetail.widthAnchor.constraint(lessThanOrEqualToConstant: 390),
        ])

        showStatus("Starting Toksnip", "Opening your local workspace…", busy: true)
        window.center()
        window.makeKeyAndOrderFront(nil)
    }

    private func showStatus(_ title: String, _ detail: String, busy: Bool = false) {
        webView.isHidden = true
        statusView.isHidden = false
        statusTitle.stringValue = title
        statusDetail.stringValue = detail
        retry.isHidden = busy
        retry.isEnabled = !stopping
        progress.isHidden = !busy
        if busy { progress.startAnimation(nil) } else { progress.stopAnimation(nil) }
    }

    private func startBackend() {
        guard backend == nil, !quitting else { return }
        localURL = nil
        outputBuffer.removeAll()
        showStatus("Starting Toksnip", "Opening your local workspace…", busy: true)

        guard let resources = Bundle.main.resourceURL else {
            showStatus("Toksnip couldn’t start", "The application resources are missing. Reinstall Toksnip and try again.")
            return
        }
        let web = resources.appendingPathComponent("web", isDirectory: true)
        let executable = resources.appendingPathComponent("backend/toksnip-api")
        let files = FileManager.default
        guard files.fileExists(atPath: web.appendingPathComponent("index.html").path),
              files.isExecutableFile(atPath: executable.path) else {
            showStatus("Toksnip couldn’t start", "The bundled workspace or local service is missing. Reinstall Toksnip and try again.")
            return
        }

        let dataDirectory: URL
        do {
            let appSupport = try files.url(for: .applicationSupportDirectory, in: .userDomainMask, appropriateFor: nil, create: true)
            dataDirectory = appSupport.appendingPathComponent("Toksnip", isDirectory: true)
            try files.createDirectory(at: dataDirectory, withIntermediateDirectories: true)
        } catch {
            showStatus("Toksnip couldn’t start", "Check that you have write access to your Application Support folder.")
            return
        }

        let process = Process()
        let pipe = Pipe()
        process.executableURL = executable
        process.currentDirectoryURL = dataDirectory
        process.arguments = [
            "--web-dir", web.path,
            "--data-dir", dataDirectory.path,
            "--parent-pid", String(ProcessInfo.processInfo.processIdentifier),
        ]
        var environment = ProcessInfo.processInfo.environment
        environment["TOKSNIP_DESKTOP_KEY"] = launchKey
        process.environment = environment
        process.standardOutput = pipe
        let reader = pipe.fileHandleForReading
        reader.readabilityHandler = { [weak self, weak process] handle in
            let bytes = handle.availableData
            if bytes.isEmpty {
                handle.readabilityHandler = nil
                return
            }
            DispatchQueue.main.async {
                guard let self, let process, self.backend === process else { return }
                self.readOutput(bytes)
            }
        }
        process.terminationHandler = { [weak self] finished in
            DispatchQueue.main.async { self?.backendExited(finished) }
        }
        backend = process
        output = reader

        do {
            try process.run()
        } catch {
            clearBackend()
            try? pipe.fileHandleForWriting.close()
            showStatus("Toksnip couldn’t start", "The bundled local service failed to launch. Try again or reinstall Toksnip.")
            return
        }
        launchTimer = Timer.scheduledTimer(timeInterval: 60, target: self, selector: #selector(startupTimedOut), userInfo: nil, repeats: false)
    }

    private func readOutput(_ bytes: Data) {
        guard localURL == nil, !stopping, !quitting else { return }
        outputBuffer.append(bytes)
        let prefix = "TOKSNIP_PORT="
        while let end = outputBuffer.firstIndex(of: 0x0a) {
            let line = String(decoding: outputBuffer[..<end], as: UTF8.self)
            outputBuffer.removeSubrange(...end)
            guard line.hasPrefix(prefix),
                  let port = UInt16(line.dropFirst(prefix.count).trimmingCharacters(in: .whitespacesAndNewlines)),
                  port > 0, let url = URL(string: "http://127.0.0.1:\(port)/") else { continue }
            outputBuffer.removeAll()
            localURL = url
            showStatus("Starting Toksnip", "Loading the workspace…", busy: true)
            loadAuthenticatedHome()
            refreshToday()
            if let saved = AccountConnection.load() { handOver(saved) }
            return
        }
        if outputBuffer.count > 65_536 { outputBuffer.removeAll() }
    }

    @objc private func startupTimedOut() {
        launchTimer = nil
        stopBackend()
        showStatus("Toksnip took too long to start", "Try restarting the local workspace.")
    }

    private func stopBackend() {
        launchTimer?.invalidate()
        launchTimer = nil
        localURL = nil
        webView.stopLoading()
        guard let backend, backend.isRunning, !stopping else { return }
        stopping = true
        backend.terminate()
        stopTimer = Timer.scheduledTimer(timeInterval: 2, target: self, selector: #selector(forceStopBackend), userInfo: nil, repeats: false)
    }

    @objc private func forceStopBackend() {
        stopTimer = nil
        if let backend, backend.isRunning { kill(backend.processIdentifier, SIGKILL) }
        if quitting { NSApp.reply(toApplicationShouldTerminate: true) }
    }

    private func clearBackend() {
        launchTimer?.invalidate()
        launchTimer = nil
        stopTimer?.invalidate()
        stopTimer = nil
        output?.readabilityHandler = nil
        try? output?.close()
        output = nil
        backend = nil
        localURL = nil
        stopping = false
    }

    private func backendExited(_ process: Process) {
        guard backend === process else { return }
        let expected = stopping
        clearBackend()
        if quitting {
            NSApp.reply(toApplicationShouldTerminate: true)
        } else if expected {
            retry.isEnabled = true
        } else {
            showStatus("The local service stopped", "Restart the workspace to continue. (Exit code \(process.terminationStatus).)")
        }
    }

    private func loadAuthenticatedHome() {
        guard let localURL else { return }
        var request = URLRequest(url: localURL, cachePolicy: .reloadIgnoringLocalCacheData)
        request.setValue(launchKey, forHTTPHeaderField: "X-Toksnip-Launch")
        webView.load(request)
    }

    private func isLocal(_ url: URL) -> Bool {
        guard let localURL else { return false }
        return url.scheme == localURL.scheme && url.host == localURL.host && url.port == localURL.port
            && url.user == nil && url.password == nil
    }

    private func isExternalLink(_ action: WKNavigationAction, url: URL) -> Bool {
        guard action.navigationType == .linkActivated, action.sourceFrame.isMainFrame,
              action.targetFrame?.isMainFrame != false else { return false }
        if url.scheme == "mailto" {
            return url.path.contains("@") && url.query == nil && url.fragment == nil
        }
        return action.request.httpMethod == "GET"
            && (url.scheme == "http" || url.scheme == "https") && url.host != nil
            && url.user == nil && url.password == nil
    }

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = action.request.url else { decisionHandler(.cancel); return }
        if isLocal(url) {
            decisionHandler(.allow)
        } else if isExternalLink(action, url: url), action.targetFrame == nil {
            // WKUIDelegate handles this user-requested new window.
            decisionHandler(.allow)
        } else {
            decisionHandler(.cancel)
            if isExternalLink(action, url: url) { NSWorkspace.shared.open(url) }
        }
    }

    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration,
                 for action: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        guard action.targetFrame == nil, let url = action.request.url else { return nil }
        if isLocal(url), action.navigationType == .linkActivated {
            webView.load(action.request)
        } else if isExternalLink(action, url: url) {
            NSWorkspace.shared.open(url)
        }
        return nil
    }

    func webView(_ webView: WKWebView, decidePolicyFor response: WKNavigationResponse,
                 decisionHandler: @escaping (WKNavigationResponsePolicy) -> Void) {
        guard let url = response.response.url, isLocal(url) else { decisionHandler(.cancel); return }
        if response.isForMainFrame, let http = response.response as? HTTPURLResponse, http.statusCode >= 400 {
            decisionHandler(.cancel)
            navigationFailed()
        } else {
            decisionHandler(.allow)
        }
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        guard let url = webView.url, isLocal(url) else { return }
        launchTimer?.invalidate()
        launchTimer = nil
        progress.stopAnimation(nil)
        statusView.isHidden = true
        webView.isHidden = false
        window.makeFirstResponder(webView)
    }

    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        navigationFailed(error)
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        navigationFailed(error)
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        navigationFailed()
    }

    private func navigationFailed(_ error: Error? = nil) {
        guard localURL != nil else { return }
        if let error = error as NSError?, error.domain == NSURLErrorDomain, error.code == NSURLErrorCancelled { return }
        launchTimer?.invalidate()
        launchTimer = nil
        showStatus("The workspace couldn’t load", "Try opening the workspace again.")
    }

    @objc private func reloadWorkspace() {
        if backend == nil {
            startBackend()
        } else if localURL != nil, statusView.isHidden {
            webView.reloadFromOrigin()
        } else if localURL != nil {
            showStatus("Opening Toksnip", "Loading the workspace…", busy: true)
            launchTimer?.invalidate()
            launchTimer = Timer.scheduledTimer(timeInterval: 60, target: self, selector: #selector(startupTimedOut), userInfo: nil, repeats: false)
            loadAuthenticatedHome()
        }
    }

    @objc private func goHome() {
        guard statusView.isHidden, let localURL else { return }
        webView.load(URLRequest(url: localURL))
    }

    @objc private func goBack() { webView.goBack() }
    @objc private func goForward() { webView.goForward() }
    @objc private func zoomIn() { webView.pageZoom = min(2, webView.pageZoom + 0.1) }
    @objc private func zoomOut() { webView.pageZoom = max(0.6, webView.pageZoom - 0.1) }
    @objc private func resetZoom() { webView.pageZoom = 1 }

    private func buildMenus() {
        let main = NSMenu()
        func submenu(_ title: String) -> NSMenu {
            let item = NSMenuItem()
            let menu = NSMenu(title: title)
            item.submenu = menu
            main.addItem(item)
            return menu
        }
        @discardableResult
        func add(_ menu: NSMenu, _ title: String, _ action: Selector, _ key: String = "",
                 target: AnyObject? = nil, modifiers: NSEvent.ModifierFlags = [.command]) -> NSMenuItem {
            let item = NSMenuItem(title: title, action: action, keyEquivalent: key)
            item.target = target
            item.keyEquivalentModifierMask = modifiers
            menu.addItem(item)
            return item
        }

        let app = submenu("Toksnip")
        add(app, "About Toksnip", #selector(NSApplication.orderFrontStandardAboutPanel(_:)), target: NSApp)
        app.addItem(.separator())
        add(app, "Hide Toksnip", #selector(NSApplication.hide(_:)), "h", target: NSApp)
        add(app, "Hide Others", #selector(NSApplication.hideOtherApplications(_:)), "h", target: NSApp, modifiers: [.command, .option])
        add(app, "Show All", #selector(NSApplication.unhideAllApplications(_:)), target: NSApp)
        app.addItem(.separator())
        add(app, "Quit Toksnip", #selector(NSApplication.terminate(_:)), "q", target: NSApp)

        let file = submenu("File")
        add(file, "Close Window", #selector(NSWindow.performClose(_:)), "w")

        let edit = submenu("Edit")
        add(edit, "Undo", Selector(("undo:")), "z")
        add(edit, "Redo", Selector(("redo:")), "z", modifiers: [.command, .shift])
        edit.addItem(.separator())
        add(edit, "Cut", #selector(NSText.cut(_:)), "x")
        add(edit, "Copy", #selector(NSText.copy(_:)), "c")
        add(edit, "Paste", #selector(NSText.paste(_:)), "v")
        add(edit, "Select All", #selector(NSText.selectAll(_:)), "a")
        edit.addItem(.separator())
        shortcutItems.append(add(edit, "Shorten Selection", #selector(compressSelection), target: self))

        let view = submenu("View")
        add(view, "Stats", #selector(goHome), "h", target: self, modifiers: [.command, .shift])
        add(view, "Back", #selector(goBack), "[", target: self)
        add(view, "Forward", #selector(goForward), "]", target: self)
        add(view, "Reload Workspace", #selector(reloadWorkspace), "r", target: self)
        view.addItem(.separator())
        add(view, "Zoom In", #selector(zoomIn), "=", target: self)
        add(view, "Zoom Out", #selector(zoomOut), "-", target: self)
        add(view, "Actual Size", #selector(resetZoom), "0", target: self)
        view.addItem(.separator())
        add(view, "Enter Full Screen", #selector(NSWindow.toggleFullScreen(_:)), "f", modifiers: [.command, .control])

        let windows = submenu("Window")
        add(windows, "Minimize", #selector(NSWindow.performMiniaturize(_:)), "m")
        add(windows, "Zoom", #selector(NSWindow.performZoom(_:)))
        NSApp.windowsMenu = windows
        NSApp.mainMenu = main
    }
}
