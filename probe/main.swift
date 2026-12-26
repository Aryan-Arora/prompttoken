import AppKit
import ApplicationServices
let args = CommandLine.arguments  // bundle, action(return|esc|none), shot
let app = NSApplication.shared
app.setActivationPolicy(.accessory)
func say(_ s: String) { print(s); fflush(stdout) }
func attr(_ e: AXUIElement, _ n: String) -> CFTypeRef? { var r: CFTypeRef?; let s = AXUIElementCopyAttributeValue(e, n as CFString, &r); if s != .success { say("   \(n): error \(s.rawValue)") }; return r }
func key(_ code: CGKeyCode) { for d in [true,false] { let e = CGEvent(keyboardEventSource: nil, virtualKey: code, keyDown: d); say("   key \(code) flags would be \(e?.flags.rawValue ?? 0)"); e?.flags = []; e?.post(tap: .cghidEventTap) } }
Task { @MainActor in
    say("trusted \(AXIsProcessTrusted())")
    let shortcut = CompressShortcut()
    shortcut.endpoint = { (URL(string: "http://127.0.0.1:8765")!, "k") }
    guard let front = NSWorkspace.shared.frontmostApplication else { say("no front"); exit(1) }
    say("front \(front.bundleIdentifier ?? "?")")
    if front.bundleIdentifier != args[1] { NSRunningApplication.runningApplications(withBundleIdentifier: args[1]).first?.activate(); try? await Task.sleep(nanoseconds: 1_000_000_000) }
    let target = NSWorkspace.shared.frontmostApplication!
    say("target \(target.bundleIdentifier ?? "?")")
    if args[2] == "diag" {
        let a = AXUIElementCreateApplication(target.processIdentifier); let t = Date()
        func ms() -> Int { Int(Date().timeIntervalSince(t) * 1000) }
        func focus(_ e: AXUIElement) -> String { var r: CFTypeRef?; let s = AXUIElementCopyAttributeValue(e, "AXFocusedUIElement" as CFString, &r); if s != .success { return "err \(s.rawValue)" }; var q: CFTypeRef?; AXUIElementCopyAttributeValue(r as! AXUIElement, "AXRole" as CFString, &q); return (q as? String) ?? "?" }
        func poll(_ label: String, _ n: Int) async -> Bool { var last = ""; for _ in 0..<n { let f = focus(a) + " / system " + focus(AXUIElementCreateSystemWide()); if f != last { say("  \(ms()) ms \(label): \(f)"); last = f }; if f.contains("AXText") { return true }; try? await Task.sleep(nanoseconds: 100_000_000) }; return false }
        if await poll("plain", 10) { exit(0) }
        for name in ["AXManualAccessibility", "AXEnhancedUserInterface"] { let s = AXUIElementSetAttributeValue(a, name as CFString, kCFBooleanTrue); say("  set \(name): \(s.rawValue)"); if await poll(name, 40) { break } }
        exit(0)
    }
    let before = NSPasteboard.general.changeCount
    let t0 = Date()
    let reading = await TextBox.read(target)
    switch reading { case .box(let b): say("READ box \(b.text.debugDescription)"); case .refused(let r): say("READ refused \(r)"); case .empty: say("READ empty"); case .unknown: say("READ unknown") }
    say("   took \(Int(Date().timeIntervalSince(t0)*1000)) ms, clipboard touched \(NSPasteboard.general.changeCount != before)")
    let a = AXUIElementCreateApplication(target.processIdentifier)
    if let f = attr(a, "AXFocusedUIElement") { let e = f as! AXUIElement
        for n in ["AXRole","AXSubrole","AXNumberOfCharacters","AXSelectedTextRange","AXSelectedText","AXPlaceholderValue"] { if let v = attr(e, n) { say("   \(n): \(String(describing: v).prefix(160))") } }
        say("   AXValue \(((attr(e,"AXValue") as? String) ?? "nil").prefix(300).debugDescription)")
        var b = DarwinBoolean(false); AXUIElementIsAttributeSettable(e, "AXValue" as CFString, &b); say("   settable \(b.boolValue)") }
    if args[2] == "none" { exit(0) }
    shortcut.run()
    var shown = false
    for _ in 0..<60 { try? await Task.sleep(nanoseconds: 100_000_000)
        if shortcut.preview.window.isVisible && shortcut.preview.window.frame.width > 400 { shown = true; break }
        if !shortcut.preview.noticeLabel.stringValue.isEmpty { break } }
    say("preview shown \(shown)")
    try? await Task.sleep(nanoseconds: 600_000_000)
    let p = Process(); p.executableURL = URL(fileURLWithPath: "/usr/sbin/screencapture"); p.arguments = ["-x", args[3]]; try? p.run(); p.waitUntilExit()
    if shown { key(args[2] == "return" ? 36 : args[2] == "keep" ? 40 : args[2] == "tab" ? 48 : 53) }
    if args[2] == "tab" { try? await Task.sleep(nanoseconds: 1_500_000_000); say("after tab visible \(shortcut.preview.window.isVisible)"); let q = Process(); q.executableURL = p.executableURL; q.arguments = ["-x", args[3] + "-tab.png"]; try? q.run(); q.waitUntilExit(); key(36) }
    try? await Task.sleep(nanoseconds: 2_500_000_000)
    say("notice: \(shortcut.preview.noticeLabel.stringValue)")
    say("clipboard after: \(NSPasteboard.general.string(forType: .string)?.prefix(60) ?? "nil")")
    exit(0)
}
app.run()
