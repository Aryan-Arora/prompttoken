import { APP_DOWNLOAD_URL } from "./brand.js";

export const macSections = [
  ["mac-download", "Download"], ["mac-open", "Open it the first time"], ["mac-access", "Allow Accessibility"],
  ["mac-use", "Shorten a prompt"], ["mac-document", "Add a long document"], ["mac-privacy", "Where your text goes"],
  ["mac-problems", "Fix problems"], ["mac-remove", "Update or remove"],
];

export default function MacGuide({ navigate }) {
  return (
    <>
      <section id="mac-download">
        <h2>Download</h2>
        <div className="info-download"><a className="button button-primary" href={APP_DOWNLOAD_URL}>Download for Mac</a></div>
        <p>Free. You need a Mac with an Apple chip (M1 or later) and macOS 14 or later. On another computer, use the <a href="/compress" onClick={navigate}>web editor</a> or the <a href="/mcp" onClick={navigate}>MCP server</a>.</p>
        <p>Open the downloaded file and drag Toksnip onto the Applications folder.</p>
      </section>
      <section id="mac-open">
        <h2>Open it the first time</h2>
        <p>Apple has not checked this early version, so macOS blocks it once. Only do this for a copy you downloaded from this page.</p>
        <ol>
          <li>Open Toksnip from Applications. When macOS says it can’t be opened, click <strong>Done</strong>, not Move to Trash.</li>
          <li>Open System Settings → Privacy &amp; Security and scroll down to the message about Toksnip.</li>
          <li>Click <strong>Open Anyway</strong> and confirm with your password or Touch ID.</li>
          <li>Choose your shortcut. ⌘⇧K is suggested.</li>
        </ol>
      </section>
      <section id="mac-access">
        <h2>Allow Accessibility</h2>
        <p>macOS asks for this before an app may read or replace what you typed in another app. Open System Settings → Privacy &amp; Security → Accessibility and turn on Toksnip. Toksnip looks at the text box only when you press the shortcut.</p>
        <p>Without it, copy your text, press the shortcut, choose Copy Short and paste.</p>
      </section>
      <section id="mac-use">
        <h2>Shorten a prompt</h2>
        <ol>
          <li>Type your prompt in Claude, ChatGPT or another app. Don’t send it yet.</li>
          <li>Press your shortcut. The long and the short version appear side by side, with the left-out parts in red.</li>
          <li>Press Return to use the short one, or K to keep the long one.</li>
        </ol>
        <p>Nothing is sent until you send it. ⌘Z brings the long text back in most apps. In a document you are editing, select the part you want first.</p>
      </section>
      <section id="mac-document">
        <h2>Add a long document</h2>
        <p>Chat apps can turn a long paste into an attachment, which Toksnip cannot shorten. So copy the document, click in the empty chat box and press your shortcut <strong>instead of ⌘V</strong>. Press Return to paste the short version, then type your question.</p>
        <p>If you typed your question first, press Tab in the preview to switch to the document. Toksnip then keeps the parts that match your question.</p>
      </section>
      <section id="mac-privacy">
        <h2>Where your text goes</h2>
        <p>Toksnip shortens the text on your Mac and does not send it anywhere. The app you paste it into still sends what you submit to its own AI. Read the red parts before you use the short version: it can leave out something you need.</p>
      </section>
      <section id="mac-problems">
        <h2>Fix problems</h2>
        <dl className="info-details">
          <div><dt>The shortcut does nothing</dt><dd>Look for the scissors icon in the menu bar. If it is missing, open Toksnip. Another app may use the same keys: choose Change Shortcut… from the icon.</dd></div>
          <div><dt>There is no Use Short button</dt><dd>Accessibility is off, or you are in a terminal. In Claude Code, copy the short version and paste it.</dd></div>
          <div><dt>It asks you to select text</dt><dd>Toksnip could not read the text box, or it looks like a document. Select the text and press the shortcut again.</dd></div>
          <div><dt>It stopped working after an update</dt><dd>In the Accessibility list, remove Toksnip with the minus button, add it again and turn it on.</dd></div>
        </dl>
        <p>Something else? <a href="/support" onClick={navigate}>Tell us</a>.</p>
      </section>
      <section id="mac-remove">
        <h2>Update or remove</h2>
        <p>Toksnip does not update itself. To update, choose Quit from the scissors icon, download it again and replace the copy in Applications.</p>
        <p>To remove it, quit it and move it to the Trash. Its saved counts are in <code>~/Library/Application Support/Toksnip</code>; delete that folder too.</p>
      </section>
    </>
  );
}
