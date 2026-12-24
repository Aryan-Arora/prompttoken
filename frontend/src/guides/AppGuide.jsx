import { APP_CHECKSUM_URL, APP_DOWNLOAD_URL } from "../brand.js";
import { Code, PageLink } from "./GuideParts.jsx";

export const sections = [
  ["app-download", "Download"],
  ["app-check", "1. Check the file"],
  ["app-install", "2. Install"],
  ["app-open", "3. First open"],
  ["app-shortcut", "4. Choose your shortcut"],
  ["app-access", "5. Allow Accessibility"],
  ["app-shorten", "6. Shorten text"],
  ["app-manage", "7. Change the shortcut, close or quit"],
  ["app-privacy", "8. Privacy"],
  ["app-limits", "9. What the app does not include"],
  ["app-update", "10. Update"],
  ["app-uninstall", "11. Uninstall"],
  ["app-problems", "12. Fix problems"],
];

const numbered = { display: "grid", gap: ".75rem" };

export default function AppGuide({ navigate }) {
  return (
    <>
      <section id="app-download">
        <h2>Download the Mac app</h2>
        <div style={{ display: "flex", flexWrap: "wrap", gap: "1rem 1.5rem", alignItems: "center", margin: "1rem 0 .5rem" }}>
          <a className="button button-primary" href={APP_DOWNLOAD_URL} download>Download for Mac</a>
          <dl className="info-details" style={{ margin: 0 }}>
            <div><dt>Requires</dt><dd>An Apple Silicon Mac (M1 or later) running macOS 14 or later.</dd></div>
            <div><dt>Size</dt><dd>About 60 MB to download, about 210 MB installed.</dd></div>
            <div><dt>Price</dt><dd>Free.</dd></div>
          </dl>
        </div>
        <p>The file is Toksnip-macos-arm64.dmg. To check it, download the <a href={APP_CHECKSUM_URL}>checksum file</a> too (optional, see <a href="#app-check">step 1</a>).</p>
        <p>Intel Macs, Windows and Linux cannot run this app. Use the <PageLink href="/compress" navigate={navigate}>web editor</PageLink> or the <PageLink href="/mcp" navigate={navigate}>local MCP server</PageLink> instead.</p>
      </section>

      <section id="app-check">
        <h2>1. Check the file (optional)</h2>
        <p>This confirms the download was not damaged. It is optional.</p>
        <ol style={numbered}>
          <li>Save the checksum file in the same Downloads folder as the DMG.</li>
          <li>Open Terminal (Applications, then Utilities, then Terminal).</li>
          <li>Go to Downloads: <Code>cd ~/Downloads</Code> then press Return.</li>
          <li>Check the file: <Code>shasum -a 256 -c Toksnip-macos-arm64.dmg.sha256</Code> then press Return.</li>
          <li>Look for <code>Toksnip-macos-arm64.dmg: OK</code>. If it says FAILED, or the file cannot be opened, download both files again and do not install.</li>
        </ol>
        <p>To check which Mac you have: click the Apple menu in the top-left corner and choose About This Mac. Under Chip it should say Apple (for example, Apple M2). If it says Intel under Processor, this app will not run.</p>
      </section>

      <section id="app-install">
        <h2>2. Install</h2>
        <ol style={numbered}>
          <li>Double-click Toksnip-macos-arm64.dmg in Downloads. A window opens showing Toksnip and an Applications folder.</li>
          <li>Drag the Toksnip icon onto the Applications folder.</li>
          <li>Eject the disk: in Finder, click the eject symbol next to the Toksnip disk in the sidebar, or right-click it on the Desktop and choose Eject.</li>
          <li>You can delete the DMG now. The app has been copied to Applications.</li>
        </ol>
      </section>

      <section id="app-open">
        <h2>3. First open</h2>
        <p>macOS blocks the app the first time because it is not signed with a paid Apple Developer certificate and has not been checked by Apple. The warning does not mean the file is infected, but you should only open the app from this page. If someone sends you a copy, do not open it.</p>
        <ol style={numbered}>
          <li>Open Applications in Finder and double-click Toksnip.</li>
          <li>macOS says it cannot be opened or verified. The exact wording depends on your macOS version. Click Done (or OK). Do not move it to the Trash.</li>
          <li>Open the Apple menu, choose System Settings, then Privacy &amp; Security.</li>
          <li>Scroll down to the Security section. Find the message saying Toksnip was blocked, and click Open Anyway.</li>
          <li>Enter your Mac password or use Touch ID.</li>
          <li>In the dialog that appears, click Open.</li>
        </ol>
        <p>If there is no Open Anyway button, double-click Toksnip again so macOS shows the message, then go back to step 3.</p>
      </section>

      <section id="app-shortcut">
        <h2>4. Choose your shortcut</h2>
        <p>The first time Toksnip opens, a window titled “Welcome to Toksnip” asks for a shortcut. The suggestion is ⌘⇧K (Command, Shift and K).</p>
        <ol style={numbered}>
          <li>To use the suggestion, click Use Suggested (⌘⇧K). To pick your own, click the New shortcut field and press the keys you want.</li>
          <li>The shortcut must include ⌘ (Command), ⌃ (Control) or ⌥ (Option). Keys with only Shift, or no modifier, are refused, so normal typing is never taken over. Shortcuts your Mac depends on are refused too: ⌘A, ⌘C, ⌘V, ⌘X, ⌘Z, ⌘Q, ⌘W, ⌘Tab and ⌘Space.</li>
          <li>Choose a combination that no other app uses. ⌘ or ⌃ with a single key, such as ⌘I, usually belongs to other apps, so the window warns you first. Add ⇧ or ⌥, or click Use Anyway to keep it. If the shortcut is already taken, the window says so; see <a href="#app-problems">Fix problems</a>.</li>
          <li>Click Save. Your shortcut is now active.</li>
        </ol>
        <p>You can change it later from the menu bar icon (step 7).</p>
      </section>

      <section id="app-access">
        <h2>5. Allow Accessibility</h2>
        <p>Accessibility lets Toksnip replace selected text directly. Toksnip uses it only to press ⌘C (copy your selection) and ⌘V (paste the shorter text). Without it, the shortcut still works, but you paste the result yourself.</p>
        <ol style={numbered}>
          <li>Open the Apple menu, choose System Settings, then Privacy &amp; Security.</li>
          <li>Click Accessibility.</li>
          <li>Find Toksnip in the list and turn its switch on.</li>
          <li>If Toksnip is not in the list, click the plus button, select Toksnip in Applications, click Open, then turn its switch on. macOS asks for your Mac password.</li>
          <li>If replacing still does not work, quit Toksnip from the menu bar icon and open it again.</li>
        </ol>
        <p>The shortcut window also has an Open Accessibility Settings button that opens this page for you.</p>
        <p><strong>Without Accessibility:</strong> select text, copy it with ⌘C, press your shortcut, and the preview offers Copy only. Press ⌘C in the preview, then paste with ⌘V where you need it. The preview, the shortening and the shortcut itself all work the same.</p>
      </section>

      <section id="app-shorten">
        <h2>6. Shorten text</h2>
        <h3>With a selection (Accessibility on)</h3>
        <ol style={numbered}>
          <li>Select the text in any app, such as a mail message, a document or a web page.</li>
          <li>Press your shortcut. A small panel shows that Toksnip is working.</li>
          <li>The preview shows the shorter version, the tokens before and after, and the percentage saved. Turn on Show original text to compare.</li>
          <li>Press one key:
            <ul>
              <li><strong>Return</strong> replaces the selected text with the shorter version. ⌘Z undoes it in most apps.</li>
              <li><strong>⌘C</strong> copies the shorter version to the clipboard and leaves your document unchanged.</li>
              <li><strong>Esc</strong> closes the preview. Nothing changes.</li>
            </ul>
          </li>
        </ol>
        <p>Nothing in your document changes until you press Return.</p>
        <h3>Without Accessibility</h3>
        <p>Copy the text first with ⌘C. Press your shortcut. The preview offers Copy only: press ⌘C in the preview, then paste with ⌘V.</p>
        <h3>In a terminal or Claude Code</h3>
        <p>Toksnip cannot replace selected text in a terminal, including the one Claude Code runs in. Select the text and press your shortcut (without Accessibility, copy the text first). The preview offers Copy: press ⌘C, then paste the shorter version with ⌘V at your prompt.</p>
        <p>In a terminal inside a code editor, such as VS Code, the preview still shows Replace, because Toksnip sees only the editor. Choose Copy there too. Replace would add the shorter text at your prompt without removing the original.</p>
        <p>Token counts come from the GPT-4o tokenizer. Other models count differently, so treat the numbers as a guide.</p>
      </section>

      <section id="app-manage">
        <h2>7. Change the shortcut, close the window or quit</h2>
        <h3>Change the shortcut</h3>
        <ol style={numbered}>
          <li>Click the scissors icon in the menu bar at the top right of the screen.</li>
          <li>Choose Change Shortcut… The Toksnip Shortcut window opens, showing your current shortcut.</li>
          <li>Click the New shortcut field, press the new keys, then click Save.</li>
        </ol>
        <h3>Close the window</h3>
        <p>Closing the window does not quit Toksnip. The shortcut keeps working, and the scissors icon stays in the menu bar. To open the window again, click the scissors icon and choose Open Toksnip.</p>
        <h3>Quit</h3>
        <p>Click the scissors icon and choose Quit Toksnip. The shortcut stops working until you open Toksnip again.</p>
      </section>

      <section id="app-privacy">
        <h2>8. Privacy</h2>
        <dl className="info-details">
          <div><dt>What stays on your Mac</dt><dd>The text you shorten, the result and the token counts. The shortcut sends the text only to a local Toksnip service that runs on your Mac, at the address 127.0.0.1. It is not sent to Toksnip or to any other company.</dd></div>
          <div><dt>Where data is kept</dt><dd>Toksnip keeps its files in Application Support, in a folder called Toksnip. That folder holds saved benchmark results and tokenizer files that come with the app.</dd></div>
          <div><dt>What could use the network</dt><dd>The app itself does not send your text anywhere. If you use a tokenizer whose file is not already in the app, the local service may download that file once from the tokenizer provider. The download does not contain your text, but the provider sees your IP address, as with any download. The GPT-4o tokenizer used by the shortcut comes with the app.</dd></div>
          <div><dt>Clipboard</dt><dd>Toksnip uses the clipboard briefly. With Accessibility on, it copies your selection, reads it, pastes the shorter text, then puts back what was on the clipboard before. If you choose Copy, or without Accessibility, the shorter text stays on the clipboard until you copy something else, so other apps can read it like any copied text.</dd></div>
        </dl>
      </section>

      <section id="app-limits">
        <h2>9. What the app does not include</h2>
        <p>The Mac app uses rule-based cleanup, log compression and the question-aware and automatic methods. It does not include the methods that use an AI model to choose which words to remove (the lm, question_lm and hybrid methods). Check <PageLink href="/compress" navigate={navigate}>the web editor</PageLink> for what it offers.</p>
        <p>Shortened text can lose details. Read long or unusual text before you use it. Check names, numbers, dates, negations and anything that must stay exact, especially before you paste into a tool that acts on the text.</p>
      </section>

      <section id="app-update">
        <h2>10. Update</h2>
        <p>Toksnip does not update itself. To get a new version, install it again from this page.</p>
        <ol style={numbered}>
          <li>Download Toksnip-macos-arm64.dmg from the button at the top of this page.</li>
          <li>Quit Toksnip (scissors icon, then Quit Toksnip).</li>
          <li>Open the DMG, drag Toksnip into Applications, and click Replace when asked.</li>
          <li>Open Toksnip from Applications. If macOS shows the first-open warning again, follow <a href="#app-open">step 3</a>.</li>
          <li>If the shortcut does nothing or the preview has no Replace button, the Accessibility permission may need to be granted again. Open System Settings, go to Privacy &amp; Security, then Accessibility. Select Toksnip, click the minus button, then click the plus button and add Toksnip from Applications. Turn its switch on, then open Toksnip again.</li>
        </ol>
      </section>

      <section id="app-uninstall">
        <h2>11. Uninstall</h2>
        <ol style={numbered}>
          <li>Quit Toksnip from the scissors icon in the menu bar.</li>
          <li>In Applications, move Toksnip to the Trash.</li>
          <li>In System Settings, go to Privacy &amp; Security, then Accessibility. Select Toksnip and click the minus button.</li>
          <li>In Finder, press Shift-Command-G, paste <Code>~/Library/Application Support/Toksnip</Code>, and press Return. Move the Toksnip folder to the Trash. It holds only Toksnip's saved results and tokenizer files.</li>
          <li>Empty the Trash.</li>
        </ol>
      </section>

      <section id="app-problems">
        <h2>12. Fix problems</h2>
        <dl className="info-details">
          <div><dt>"Can't be opened" or "cannot be verified"</dt><dd>This is expected the first time. Follow <a href="#app-open">First open</a>. If Open Anyway is missing, double-click Toksnip again first.</dd></div>
          <div><dt>The shortcut does nothing</dt><dd>Check that Toksnip is running: the scissors icon should be in the menu bar. If it is not, open Toksnip from Applications. Check that the shortcut includes ⌘, ⌃ or ⌥, and that no other app uses the same keys.</dd></div>
          <div><dt>Shortcut already used</dt><dd>The window says “is already used by another app or by macOS”. Pick a different combination and click Save. If Toksnip says it could not register the shortcut, another app may be using it, so the shortcut is off. Click the scissors icon, choose Change Shortcut…, and pick another one. Until a new shortcut works, the previous one keeps working.</dd></div>
          <div><dt>"Select some text first, then press ⌘⇧K." (your shortcut is shown)</dt><dd>With Accessibility on, Toksnip found no selection when you pressed the shortcut. Select the text, then press the shortcut again. Some fields, such as password boxes, do not let apps copy text.</dd></div>
          <div><dt>Replace is missing from the preview</dt><dd>Accessibility is off, or you are in a terminal, where selected text cannot be replaced. Press ⌘C in the preview, then paste with ⌘V. To get Replace, allow Toksnip under Accessibility and open Toksnip again.</dd></div>
          <div><dt>"Nothing to shorten here."</dt><dd>The shorter version was not smaller, so Toksnip left your text alone. Try a longer text, or check the web editor for other options.</dd></div>
          <div><dt>"Copy some text first, then press ⌘⇧K." (your shortcut is shown)</dt><dd>Without Accessibility, the shortcut shortens what is on the clipboard, and the clipboard was empty or had no text. Copy the text with ⌘C, then press the shortcut.</dd></div>
          <div><dt>"The selection has no text."</dt><dd>Accessibility is on, but the selection contains no text (for example, only an image). Select some text and try again.</dd></div>
          <div><dt>"Toksnip is still starting. Try again in a moment."</dt><dd>The local service has not finished starting. Wait a few seconds and press the shortcut again.</dd></div>
          <div><dt>"Could not reach the local Toksnip service."</dt><dd>The shortcut could not connect to the service on your Mac. Quit Toksnip from the scissors icon, open it again, and try once more.</dd></div>
          <div><dt>App stuck starting: "Toksnip couldn’t start" or "Toksnip took too long to start"</dt><dd>The window shows this when the local service fails or is slow. Click Try Again. If it keeps failing, quit Toksnip, open it again, and check that you have write access to your Application Support folder. If it still fails, install the app again from this page.</dd></div>
          <div><dt>Accessibility is on but it does not work after an update</dt><dd>Remove Toksnip from the Accessibility list with the minus button, add it again with the plus button, turn its switch on, and open Toksnip again. See <a href="#app-update">Update</a>.</dd></div>
        </dl>
      </section>
    </>
  );
}
