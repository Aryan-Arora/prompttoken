import MacGuide, { macSections } from "./MacGuide.jsx";
import { useEffect } from "react";
import { CLAUDE_MCP_COMMAND, SETUP_COMMAND, CONTACT_PHONE, LEGAL_JURISDICTION, LEGAL_UPDATED, OPERATOR_ADDRESS, OPERATOR_NAME, PRIVACY_EMAIL, REPOSITORY_URL, SUPPORT_EMAIL } from "./brand.js";
import { discovery } from "./Discovery.jsx";
import CopyButton from "./CopyButton.jsx";
import { DESKTOP_BUILD } from "./api.js";
import { AGENT_PROMPT } from "./brand.js";
import "./InfoPages.css";

function ExampleCode({ children }) {
  return (
    <div className="info-example">
      <pre><code>{children}</code></pre>
      <CopyButton text={children} />
    </div>
  );
}

export const infoPages = [
  { path: "/start", label: "Get started" },
  { path: "/docs", label: "Documentation" },
  { path: "/support", label: "Support" },
  { path: "/privacy", label: "Privacy" },
  { path: "/terms", label: "Terms" },
  { path: "/refunds", label: "Cancellation and refunds" },
  { path: "/shipping", label: "Shipping and delivery" },
  { path: "/contact", label: "Contact" },
  { path: "/security", label: "Security" },
];

function PageLink({ href, navigate, children }) {
  return <a href={href} onClick={navigate}>{children}</a>;
}

function PrivacyContact() {
  return PRIVACY_EMAIL ? (
    <p>Email <a href={`mailto:${PRIVACY_EMAIL}`}>{PRIVACY_EMAIL}</a> with a brief description of your request. Include only the information needed to respond.</p>
  ) : (
    <p>A private contact address is pending for this preview. Keep privacy requests and personal information out of public issue reports.</p>
  );
}

function openFeedback() {
  window.dispatchEvent(new Event("toksnip:feedback"));
}

function GetStarted({ navigate }) {
  return (
    <>
      <section id="start-limit">
        <h2>Make your Claude Code limit last longer</h2>
        <p>Usage limits count what you send, and long logs and files fill them fastest. Toksnip shortens that text first, so the same limit fits more. If you mostly use Claude Code, start with <a href="#start-mcp">step 2</a>. <PageLink href="/claude-code-limit" navigate={navigate}>See what it saved in our measurements</PageLink>.</p>
      </section>
      <section id="start-try">
        <h2>1. Try it in your browser (1 minute)</h2>
        <p>Open an example and press <strong>Compress prompt</strong>. You can try it without an account.</p>
        <ul>
          <li><PageLink href="/compress?example=prompt" navigate={navigate}>Shorten a code review prompt</PageLink> and check that the instruction to keep the public API unchanged survives.</li>
          <li><PageLink href="/compress?example=logs" navigate={navigate}>Condense a server log</PageLink> to spot a slow query and a payment timeout.</li>
          <li><PageLink href="/compress?example=document" navigate={navigate}>Trim a policy document</PageLink> around a question about home office expenses.</li>
          <li><PageLink href="/compress?example=support" navigate={navigate}>Inspect a support prompt</PageLink> to see when Auto skips compression.</li>
        </ul>
        <p>Then paste your own. The Changes panel shows every word that was removed.</p>
      </section>
      <section id="start-good-at">
        <h2>What it is good and bad at</h2>
        <dl className="info-details">
          <div><dt>Good</dt><dd>Logs and command output, long documents when you say what you want from them, prompts with a lot of pasted context, and chatty requests full of “I was wondering if you could please…”.</dd></div>
          <div><dt>Not much use</dt><dd>Short, direct prompts (there is little to cut; Toksnip says “already lean”), maths problems (left alone on purpose), and source files. Code is kept exactly unless you choose Aggressive and name a function; JSON, stack traces and diffs do get shorter.</dd></div>
          <div><dt>Watch out</dt><dd>With a question, sentences are matched by shared words. Ask with the document's own words (“outage”, not “internet was down”), and glance at the removed text.</dd></div>
          <div><dt>Protect instructions</dt><dd>Text you lock stays byte for byte. The web editor sends submitted text to the configured Toksnip API. Use the local MCP server for local processing and check what your host shares with its model.</dd></div>
        </dl>
      </section>
      <section id="start-mcp">
        <h2>2. Use it in Claude Code or Cursor (5 minutes)</h2>
        <p><PageLink href="/mcp" navigate={navigate}>Choose your MCP client and installation method</PageLink> or follow the quick setup below.</p>
        <p>Let your coding assistant read long files through Toksnip before you paste the content into chat. The local server returns a shorter version to the host.</p>
        <p>The quickest way is to paste this into Claude Code, Codex or Cursor. The page asks your agent to tell you what will change, and wait for your yes, before it sets anything up.</p>
        <ExampleCode>{AGENT_PROMPT}</ExampleCode>
        <p>To do it yourself instead:</p>
        <ol>
          <li>Install <a href="https://docs.astral.sh/uv/getting-started/installation/">uv</a> if you don't have it: <code>curl -LsSf https://astral.sh/uv/install.sh | sh</code> (Mac and Linux) or <code>brew install uv</code>.</li>
          <li>Run this. It connects Claude Code, Codex and Cursor, then shows the saving on a sample log.</li>
        </ol>
        <ExampleCode>{SETUP_COMMAND}</ExampleCode>
        <p>To add it by hand instead:</p>
        <h3>Claude Code</h3>
        <ExampleCode>{CLAUDE_MCP_COMMAND}</ExampleCode>
        <h3>Cursor</h3>
        <p>Add to <code>~/.cursor/mcp.json</code>:</p>
        <ExampleCode>{`{
  "mcpServers": {
    "toksnip": {
      "command": "uvx",
      "args": ["--from", "toksnip", "toksnip-mcp"]
    }
  }
}`}</ExampleCode>
        <p>The first run downloads Toksnip and its dependencies. Try asking “Read logs/app.log with Toksnip and tell me why the payments failed.” More tools and other editors are in the <PageLink href="/docs#mcp-direction" navigate={navigate}>documentation</PageLink>.</p>
      </section>
      <section id="start-api">
        <h2>3. Call it from your code</h2>
        <p>Sign in, create a key under <PageLink href="/account" navigate={navigate}>Account</PageLink>, and send text to <code>/api/v1/compress</code> with <code>method: "auto"</code>. See <PageLink href="/docs#api" navigate={navigate}>Use the API</PageLink>.</p>
      </section>
      <section id="start-feedback">
        <h2>Tell us what broke</h2>
        <p>If something is confusing or missing, use the <button type="button" className="info-inline-button" onClick={openFeedback}>Feedback</button> link in the footer. Only what you type is sent.</p>
      </section>
    </>
  );
}

function Documentation({ navigate }) {
  return (
    <>
      <section id="what-is-toksnip">
        <h2>What does Toksnip do?</h2>
        <p>Toksnip reduces the input tokens you send to a language model. It can remove filler from a prompt, group repetitive log lines or keep the parts of a document relevant to a question. You can compare the original and compressed text before using it.</p>
        <p>For a stack trace, <PageLink href="/log-compressor" navigate={navigate}>try a sample log</PageLink> and check the error, timestamps and unusual values. For short instructions or maths, leaving the text intact can be safer. <PageLink href="/research" navigate={navigate}>See the measurements and limits</PageLink>.</p>
        <p>Use the web app for a quick check, the <a href="#api">REST API</a> for an application, or the <a href="/mcp" onClick={navigate}>local MCP server</a> for Claude Code and Cursor. The MCP server returns a preview and cannot paste into a chat or send a message.</p>
      </section>
      <section id="analyze-prompt">
        <h2>Analyze a prompt</h2>
        <ol>
          <li>Open <PageLink href="/analyze" navigate={navigate}>Analyze</PageLink> and paste a prompt or load the example.</li>
          <li>Choose the tokenizers to compare and run the analysis.</li>
          <li>Review the count for each tokenizer. Select a result to inspect individual token boundaries, then review the lint findings for patterns worth checking.</li>
        </ol>
        <p>Counts describe the text you enter. A model provider may count extra tokens for message formatting, tools, or other request fields.</p>
      </section>
      <section id="compress-prompt">
        <h2>Compress a prompt</h2>
        <ol>
          <li>Open <PageLink href="/compress" navigate={navigate}>Compress</PageLink> and enter a prompt.</li>
          <li>Select important text and choose <strong>Protect selection</strong>. Reapply protections after editing the prompt.</li>
          <li>Start with rule-based cleanup for filler, repeated sentences, and whitespace. Question-aware methods need the question the reduced prompt should answer. Model-based methods can download model files on first use.</li>
          <li>Compare the original and output. Check the protected-span count, review flagged changes, and copy the result when it fits your use case.</li>
        </ol>
        <p>Compression can remove context or alter meaning. Run your own evaluation before replacing a prompt in a deployed system.</p>
      </section>
      <section id="read-benchmarks">
        <h2>Read and run benchmarks</h2>
        <p>Open <PageLink href="/benchmarks" navigate={navigate}>Benchmarks</PageLink> to browse saved runs. Compare the original score, sample size, answer model, token counter, and confidence interval before interpreting a result.</p>
        <p>To run an experiment, select a dataset and the available settings, then choose <strong>Run benchmark</strong>. The seed controls which examples are sampled. The first run may take several minutes while models or datasets download.</p>
        <p>Quality retained compares scores against the uncompressed baseline for that run. A weak baseline can make the ratio unstable. These results describe the selected experiment and comparisons on other prompts require separate evaluation.</p>
      </section>
      <section id="api">
        <h2>Use the API</h2>
        <p>Create a key under <PageLink href="/account" navigate={navigate}>Account</PageLink>, keep it in an environment variable such as <code>TOKSNIP_API_KEY</code>, and send it with each request. The request body is the same as on the Compress page; <code>method: "auto"</code> is a good default. Each request counts towards a free monthly allowance of input tokens, and its token counts appear in your Savings.</p>
        <ExampleCode>{`curl https://toksnip.vercel.app/api/v1/compress \\
  -H "Authorization: Bearer $TOKSNIP_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"text": "Your long prompt", "method": "auto"}'`}</ExampleCode>
        <p>Useful fields: <code>query</code> (the question, when the text is a document), <code>level</code> (<code>light</code>, <code>medium</code>, <code>aggressive</code>), <code>protected_spans</code> (character ranges kept exactly), and <code>stable_prefix_chars</code> (keep a system prompt byte-for-byte so your provider’s prompt cache still hits). The reply has <code>compressed</code>, <code>tokens</code>, <code>lost</code> (risky items removed) and <code>warnings</code>. Python users can wrap an OpenAI or Anthropic client with the <code>toksnip-sdk</code> package in the repository.</p>
      </section>
      <section id="mac-shortcut">
        <h2>Shorten text anywhere on your Mac</h2>
        {!DESKTOP_BUILD && <p><PageLink href="/download" navigate={navigate}>Download the Mac app</PageLink> for Apple Silicon Macs with macOS 14 or later.</p>}
        <p>With the Toksnip Mac app running, type in any app, such as a chat box or an email, and press your shortcut. Toksnip takes the text box you are typing in. For a long document, copy it, click in the chat box and press your shortcut instead of ⌘V. In a document you are editing, select the part you want first. You choose it when you first open the app, and can change it from the scissors icon in the menu bar. A preview shows the long and the short version side by side, with the left-out parts in red. Press Return to use the short one, K to keep the long one or ⌘C to copy the short one. Nothing is sent until you send it. ⌘Z undoes a replacement in most apps.</p>
        <p>Reading and replacing your text directly needs the Accessibility permission: System Settings → Privacy &amp; Security → Accessibility → turn on Toksnip. Without it, copy the text, press your shortcut, choose Copy Short and paste. Do the same in a terminal, including Claude Code. The shortcut keeps working after you close the window; quit from the scissors icon in the menu bar.</p>
      </section>
      <section id="local-setup">
        <h2>Run Toksnip locally</h2>
        <p>From the project root, start the backend in one terminal.</p>
        <ExampleCode>{`cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-ml.txt
uvicorn app.main:app --reload --port 8000`}</ExampleCode>
        <p>From the project root in a second terminal, start the frontend, then open <a href="http://localhost:5173">localhost:5173</a>.</p>
        <ExampleCode>{`cd frontend
npm install
npm run dev`}</ExampleCode>
        <p>The Apple Silicon Mac app bundles the backend and launches it automatically. {!DESKTOP_BUILD && "It has no download yet. "}See the <a href={REPOSITORY_URL}>project repository</a> for build prerequisites.</p>
      </section>
      <section id="mcp-direction">
        <h2>Use Toksnip in Claude, Cursor or VS Code (MCP)</h2>
        <p><PageLink href="/mcp" navigate={navigate}>Generate your setup commands and verify the connection</PageLink>.</p>
        <p>Toksnip runs as a small local MCP server. Your AI tool starts it on your computer and asks it to count or compress text. Your text is never sent to Toksnip’s servers. If you switch on <PageLink href="/privacy#shared-savings" navigate={navigate}>sharing</PageLink>, daily totals of tokens saved are; it is off unless you say yes. The server only returns previews: it cannot paste, send, or replace anything.</p>
        <ol>
          <li>Install <a href="https://docs.astral.sh/uv/getting-started/installation/">uv</a>. The commands below use <code>uvx</code> to get Toksnip from PyPI. If you prefer pip, run <code>pip install toksnip</code> with Python 3.11 or later and use <code>toksnip-mcp</code> as the command without arguments.</li>
          <li>Run <code>{SETUP_COMMAND}</code> to connect Claude Code, Codex and Cursor in one go, or add it to your tool with one of the snippets below.</li>
          <li>Ask your assistant, for example: “Compress this with Toksnip before we use it.”</li>
        </ol>
        <h3>Claude Code</h3>
        <ExampleCode>{CLAUDE_MCP_COMMAND}</ExampleCode>
        <h3>Claude Desktop</h3>
        <p>Settings → Developer → Edit config, then add:</p>
        <ExampleCode>{`{
  "mcpServers": {
    "toksnip": { "command": "uvx", "args": ["--from", "toksnip", "toksnip-mcp"] }
  }
}`}</ExampleCode>
        <h3>Cursor</h3>
        <p>Add to <code>~/.cursor/mcp.json</code> (or <code>.cursor/mcp.json</code> in a project):</p>
        <ExampleCode>{`{
  "mcpServers": {
    "toksnip": { "command": "uvx", "args": ["--from", "toksnip", "toksnip-mcp"] }
  }
}`}</ExampleCode>
        <h3>VS Code</h3>
        <p>Add to <code>.vscode/mcp.json</code> in your project:</p>
        <ExampleCode>{`{
  "servers": {
    "toksnip": { "type": "stdio", "command": "uvx", "args": ["--from", "toksnip", "toksnip-mcp"] }
  }
}`}</ExampleCode>
        <p>If your tool cannot find <code>uvx</code>, use its full path. On macOS and Linux, run <code>which uvx</code> to find it.</p>
        <h3>What it can do</h3>
        <p>For long inputs, ask the host to read a file through Toksnip before pasting it. The tool returns a preview to the host. Files that compress poorly may still cost more once tool overhead is included.</p>
        <ul>
          <li><code>read_file_compressed</code> and <code>read_files_compressed</code>: logs, documents (PDF, Word, Markdown) and data files, optionally with a question. Only files in the folder your tool started Toksnip in, or in <code>TOKSNIP_ALLOWED_DIRS</code>, are read, and secret files such as <code>.env</code> never are.</li>
          <li>The PyPI 0.2.0 server exposes five default tools. Command execution requires a compatible build and explicit configuration. Check the tools your host lists before relying on optional features.</li>
          <li><code>compress_prompt</code>: for a reviewable draft. A short preview by default (compressed text, token counts, risks). Pass <code>detail: "full"</code> for the word-by-word comparison. Use <code>method: "auto"</code>.</li>
          <li><code>analyze_prompt</code> and <code>list_tokenizers</code>: token counts and findings.</li>
          <li>The OpenAI and Llama-style counters are bundled and work offline. Other counters download their vocabulary once; offline, you get a clear message saying so.</li>
        </ul>
      </section>
    </>
  );
}

function Support({ navigate }) {
  return (
    <>
      <section id="common-issues">
        <h2>Common issues</h2>
        <dl className="info-details">
          <div>
            <dt>The tokenizer list or API is unavailable</dt>
            <dd>When using the browser development setup, check that the backend is running and the frontend points to it. On Mac, reopen Toksnip to start a new local backend session.</dd>
          </div>
          <div>
            <dt>The first analysis or benchmark is slow</dt>
            <dd>Some tokenizers, models, and datasets download on first use. Check your connection and available disk space. A benchmark can take several minutes.</dd>
          </div>
          <div>
            <dt>A protected span disappeared after editing</dt>
            <dd>Protect the text again after editing. Selections refer to character positions in the previous prompt.</dd>
          </div>
        </dl>
        <p>For workflows and setup, see <PageLink href="/docs" navigate={navigate}>Documentation</PageLink>.</p>
      </section>
      <section id="report-a-bug">
        <h2>Report a bug or suggest a change</h2>
        <p>Use the <a href={`${REPOSITORY_URL}/issues`}>GitHub issue tracker</a>. Include the steps to reproduce, your browser or Mac version, the method or tokenizer you chose, and a short example made up for the report. Issues are public. Remove credentials, personal information, and confidential prompts from text and screenshots.</p>
      </section>
      <section id="private-inquiries">
        <h2>Privacy questions</h2>
        <p>See the <PageLink href="/privacy" navigate={navigate}>privacy notice</PageLink> for data handling and the private contact channel.</p>
      </section>
    </>
  );
}

function Security({ navigate }) {
  return (
    <>
      <section id="security-prompts">
        <h2>Your prompts</h2>
        <ul>
          <li><strong>Not stored by default.</strong> The hosted service processes a prompt to answer the request and keeps it only if you press Save to account.</li>
          <li><strong>Counts and fingerprints, not text.</strong> For compressions counted to your account, Toksnip keeps token counts and a receipt: the method used, the warnings shown, and SHA-256 fingerprints of the text before and after. You can check any text against your receipts under Account → Audit log; the check runs in your browser.</li>
          <li><strong>Run it where your data already is.</strong> The MCP server, the <code>toksnip-proxy</code> drop-in proxy, the log tools and the Mac app (build it from source for now) compress on your own machine and need no Toksnip account. They never send your text to Toksnip. The MCP server contacts Toksnip only if you switch on sharing, and then sends daily totals of runs, tokens saved and which app. The vocabularies ship inside the package, so it works offline.</li>
          <li><strong>Your model keys stay yours.</strong> The proxy forwards your OpenAI or Anthropic key to that provider only, and never stores or logs it. The hosted website never asks for a model key.</li>
        </ul>
      </section>
      <section id="security-accounts">
        <h2>Accounts and keys</h2>
        <ul>
          <li>Sign-in is handled by Neon Auth. The API checks each session token's signature (EdDSA) against the published keys.</li>
          <li>Toksnip API keys are shown once. Only their SHA-256 hash is stored, and you can revoke a key at any time.</li>
          <li>Requests that change account data from a browser must come from Toksnip's own site (origin check), on top of the session token.</li>
          <li>Account requests are rate-limited and request bodies are size-limited.</li>
          <li>Deleting your account removes saved prompts, usage counts, receipts, API keys, settings, team membership and savings shared from connected computers.</li>
        </ul>
      </section>
      <section id="security-payments">
        <h2>Payments</h2>
        <p>Card, bank and UPI details go to the payment provider's own checkout page (Dodo Payments) and never reach Toksnip. Toksnip only receives signed notifications of plan changes, checks every signature, and applies each notification once.</p>
      </section>
      <section id="security-engineering">
        <h2>How it is built and checked</h2>
        <ul>
          <li>Every change runs the backend and SDK tests, a dependency audit for Python and JavaScript, a secret scan, a Docker build, and an install test of the MCP server on Linux, macOS and Windows.</li>
          <li>Compression never edits text you mark as protected. Risky removals (numbers, names, negations) and possible changes of meaning are flagged on every result.</li>
          <li>Quality claims come with their evidence: datasets, sample sizes, confidence intervals and failed experiments are <a href={REPOSITORY_URL + "/blob/main/docs/evidence.md"}>published in the repository</a>.</li>
          <li>The hosted service runs on Vercel, with Postgres on Neon. The model that shortens ordinary typed prompts runs on a Toksnip server at Fly.io in the United States. That server accepts requests only from Toksnip, and does not store or log prompt text.</li>
        </ul>
      </section>
      <section id="security-report">
        <h2>Report a vulnerability</h2>
        <p>Please report security issues privately{PRIVACY_EMAIL ? <> to <a href={`mailto:${PRIVACY_EMAIL}`}>{PRIVACY_EMAIL}</a></> : <> through a private security advisory on <a href={`${REPOSITORY_URL}/security/advisories/new`}>GitHub</a></>}, not in a public issue. Include steps to reproduce. Please don't access other people's data or degrade the service while testing. See also the <PageLink href="/privacy" navigate={navigate}>privacy notice</PageLink>.</p>
      </section>
    </>
  );
}

function Privacy() {
  return (
    <>
      <section id="prompt-processing">
        <h2>What happens to your prompt</h2>
        <p>When you submit a prompt for analysis or compression, the interface sends the text and relevant settings to the configured Toksnip backend. The backend processes them to return token counts, lint findings, or a shorter prompt. Toksnip does not add the prompt to your account automatically. Prompt text and results are stored only when you explicitly choose <strong>Save to account</strong>.</p>
        <dl className="info-details">
          <div><dt>Hosted website and API</dt><dd>Requests are processed on Vercel. When Auto shortens an ordinary typed prompt, its text is also sent over an encrypted connection to a Toksnip server at Fly.io in the United States, where a model scores which words matter. That server keeps the text in memory only while it scores it, and does not store or log it.</dd></div>
          <div><dt>Mac app</dt><dd>The bundled backend processes requests on your Mac over a private loopback connection. Its HTTP access log is disabled.</dd></div>
          <div><dt>Mac app stats</dt><dd>The app keeps a count of each compression in a file on your Mac: the time, where it ran, the kind of text, token counts and warning types. It never holds your text or file names, and the app does not send it. Daily totals reach Toksnip only if you switch on sharing with the <code>toksnip share</code> command. You can turn the count off or clear it in the app’s Settings.</dd></div>
          <div><dt>Signing in on the Mac app</dt><dd>Signing in is optional. It happens in your browser and creates an API key for that Mac, which the app keeps in the macOS Keychain. The app uses it to read your account’s website and API token totals. Signing in does not send the counts kept on the Mac. Signing out in the app ends the key.</dd></div>
          <div><dt>Browser or self-hosted app</dt><dd>The backend can run on your machine or on another server, depending on the installation. For a server you don’t control, check its operator’s notice for access, logging, and retention practices.</dd></div>
        </dl>
      </section>
      <section id="device-storage">
        <h2>What stays on your device or backend</h2>
        <dl className="info-details">
          <div><dt>Prompt editor</dt><dd>The current prompt is held in the running interface and shared between Analyze and Compress during that session. Clearing the editor removes the input from view. Reloading starts a fresh interface state.</dd></div>
          <div><dt>Account and saved work</dt><dd>Neon provides account authentication and stores account records and sessions. Toksnip stores only results you explicitly save: the title, original prompt text, analysis or compression result, timestamps, and your account identifier. Saved work remains until you delete the item or your account. Account deletion immediately removes your saved work and then your sign-in (name, email, password hash and sessions) from the active database.</dd></div>
          <div><dt>Usage counts</dt><dd>When you compress while signed in, or call the API with a key, Toksnip records the number of tokens before and after, the method, and the time, to show your savings and apply the free monthly API allowance. It also keeps a receipt for the audit log: the warnings shown, how many pieces were removed, and SHA-256 fingerprints of the text before and after. The text itself is not recorded; a fingerprint can only confirm a text someone already has. Counts and receipts remain until you delete your account.</dd></div>
          <div id="shared-savings"><dt>Savings shared from your computer</dt><dd>When Claude Code, Codex or Cursor uses Toksnip on your computer, the token counts stay in a file there. From version 0.3.0, <code>toksnip setup</code> asks whether to share your savings with Toksnip. Sharing is off unless you say yes. If you do, your computer sends daily totals at most once an hour: the day, which app (Claude Code, Codex, Cursor, the Mac app or “other”), how many runs and how many tokens were saved, starting from the moment you agreed. A random id for that computer goes with them, so a day is not counted twice; Toksnip stores only a one-way hash of it. Prompts, code, file names and commands are never sent, and Toksnip does not store the IP address. We use the totals to see how much Toksnip saves people. If you connect the computer to your account, they also appear on your account page and are linked to your account. Run <code>toksnip share</code> to see the exact message, <code>toksnip share off</code> to stop, and <code>toksnip share delete</code> to stop and delete what that computer sent. Deleting your account deletes the totals from computers connected to it; a computer that still has sharing on keeps sending, without a link to you, until you switch it off there.</dd></div>
          <div><dt>Savings settings and weekly email</dt><dd>The model or price you pick to show savings in dollars is stored with your account. If you switch on the weekly savings email, Toksnip stores your email address and sends a weekly summary of token counts and estimated savings through its email provider (Resend), never prompt text. Switching it off, or the unsubscribe link in any email, removes the address.</dd></div>
          <div><dt>Early access list</dt><dd>If you ask to hear when Pro or Team opens, Toksnip stores the email you typed and the plan you picked, and uses them only to tell you. Ask through the contact below to be removed.</dd></div>
          <div><dt>Feedback</dt><dd>When you use the Feedback button, Toksnip stores what you typed, the kind of feedback, the page you sent it from, the contact you chose to leave (if any), and your account identifier if you were signed in. No IP address, cookie or prompt from the page is attached. Ask through the contact below to have a message deleted.</dd></div>
          <div><dt>API keys</dt><dd>Toksnip stores a one-way hash of each key, its name, its first characters, and when it was created, last used, or revoked. The full key is shown once and cannot be recovered. Revoked keys stop working immediately; account deletion removes them.</dd></div>
          <div><dt>Backups</dt><dd>Deleting an item or account removes it from the active database. Copies in infrastructure backups, if any, can remain until the operator or provider’s backup-retention period expires and may not disappear immediately.</dd></div>
          <div><dt>First-visit tips</dt><dd>Your browser’s local storage remembers that you have seen the short tips in Analyze and Compress, so they appear once. This is never sent to Toksnip, and clearing site data removes it.</dd></div>
          <div><dt>Benchmark progress</dt><dd>The interface stores the active run identifier in session storage so it can reconnect to that run after a page reload. The identifier is cleared after the run finishes or becomes unavailable, and session storage can also be cleared through the browser.</dd></div>
          <div><dt>Saved benchmark reports</dt><dd>The backend saves JSON files with settings, scores, and, for some runs, benchmark dataset excerpts and model outputs. The benchmark runner uses selected datasets and its own test inputs. Mac results are stored in <code>~/Library/Application Support/Toksnip/results</code>. A self-hosted operator controls its backend result files. Stored files remain until removed by whoever manages that installation.</dd></div>
          <div><dt>Desktop session cookie</dt><dd>The Mac app uses a session cookie in its embedded browser to authenticate requests to its local backend for that launch.</dd></div>
          <div><dt>Clipboard</dt><dd>When you choose Copy, the app writes the compressed text to your system clipboard. Clipboard retention or syncing is controlled by your device and its settings.</dd></div>
        </dl>
      </section>
      <section id="downloading-files">
        <h2>Downloads and external links</h2>
        <p>The backend can download tokenizer tables, model files, and benchmark datasets from their providers, including Hugging Face and the sources used by tiktoken. Download providers can receive network and request information from the machine making the request. The downloaded files can remain in that machine’s cache.</p>
        <p>Hugging Face dependencies may send usage telemetry depending on their versions and configuration. Self-hosted operators can turn it off using <code>HF_HUB_DISABLE_TELEMETRY=1</code>. <a href="https://huggingface.co/docs/huggingface_hub/en/package_reference/environment_variables#hf_hub_disable_telemetry">Hugging Face telemetry settings</a>.</p>
        <p>GitHub and any other site you open from Toksnip handle your activity under their own policies. GitHub issue reports are public.</p>
      </section>
      <section id="preview-scope">
        <h2>Preview scope</h2>
        <p>Account signup is optional. Paid plans, when offered, are paid on the payment provider's own page (Dodo Payments, in US dollars or Indian rupees, including UPI): Toksnip stores your plan, its status and renewal date and the provider's customer and subscription ids, never card, bank or UPI details. On a Team plan, the owner sees the email address of each member, which is removed when the member leaves or is removed. To show prices in your currency, the site uses the country Vercel works out from your connection, or your device’s time zone; Toksnip does not store it. Toksnip includes no advertising trackers. The hosted website counts page views with Vercel Web Analytics, which uses no cookies and receives the page address, referrer, browser type, and country, never prompt text (prompts are never part of a page address). It also counts which features are used, such as a compression with Auto at Medium that saved 25–49%, a copied result, or an uploaded PDF: only the feature name and a few coarse values are sent, and only daily totals are stored, with no account, IP address, cookie or device identifier, so a count cannot be traced to you. One of the values says whether you were signed in, not who you are. Nothing is sent when your browser has Do Not Track or Global Privacy Control on. The Mac app and local installations send no analytics, apart from the savings totals described above if you switch on sharing. Local and standalone installations can continue without an account. A separately hosted service can have different practices for infrastructure logs, providers, retention, and data requests.</p>
      </section>
      <section id="privacy-requests">
        <h2>Contact and privacy requests</h2>
        {OPERATOR_NAME && <p>{OPERATOR_NAME} is the Toksnip project operator. An independent installation is managed by its own operator.</p>}
        <PrivacyContact />
        <p>If you use an independent installation, direct requests about its data handling to the person or organization operating it. Applicable law determines which privacy rights are available in your circumstances.</p>
      </section>
    </>
  );
}

function Operator() {
  return OPERATOR_NAME ? <strong>{OPERATOR_NAME}</strong> : <>the operator named on the <a href="/contact">Contact</a> page</>;
}

function SupportContact() {
  return SUPPORT_EMAIL
    ? <a href={`mailto:${SUPPORT_EMAIL}`}>{SUPPORT_EMAIL}</a>
    : <>the address on the <a href="/contact">Contact</a> page</>;
}

function Updated() {
  return <p className="info-updated">Last updated: {LEGAL_UPDATED}</p>;
}

function Terms({ navigate }) {
  return (
    <>
      <Updated />
      <section id="terms-about">
        <h2>About these terms</h2>
        <p>These terms and conditions apply to the Toksnip website, web app, API, Mac app and local MCP server (together, “Toksnip” or “the service”). Toksnip is operated by <Operator />{OPERATOR_ADDRESS && `, ${OPERATOR_ADDRESS}`}. By creating an account, buying a plan or using the service you agree to these terms. If you do not agree, do not use the service.</p>
        <p>The source code is published in the <a href={REPOSITORY_URL}>project repository</a> under its own license. That license, not these terms, governs copies of the code you run yourself. These terms govern the hosted service and paid plans.</p>
      </section>
      <section id="terms-eligibility">
        <h2>Accounts and eligibility</h2>
        <p>You must be at least 18 years old, or have the consent of a parent or guardian, to create an account or buy a plan. Give accurate account details and keep your password and API keys secret. You are responsible for activity under your account and keys. Tell us promptly at <SupportContact /> if you think a key or your account has been misused, and revoke the key on the Account page.</p>
      </section>
      <section id="terms-service">
        <h2>The service</h2>
        <p>Toksnip counts tokens and shortens prompts, logs and documents before they are sent to a language model. Using the website without an account is free. An account gives you an API key and a monthly allowance of API input tokens; the Free plan’s allowance is free every month.</p>
      </section>
      <section id="terms-plans">
        <h2>Paid plans, prices and renewal</h2>
        <ul>
          <li>Paid plans (such as Pro and Team) are monthly subscriptions. Prices are in Indian rupees for customers billed in India and in US dollars for everyone else. The site shows the price for the country you appear to be in; your billing country decides which one applies. The checkout page shows the exact amount, currency and any taxes before you pay.</li>
          <li>Payments are processed by Dodo Payments, which sells the plan to you as merchant of record, adds any taxes due and issues the receipt. Its own terms apply to the payment. Toksnip never receives or stores your card, bank or UPI details.</li>
          <li>A subscription renews automatically each month and is charged to the payment method you authorised, until you cancel. You can cancel at any time; see the <PageLink href="/refunds" navigate={navigate}>cancellation and refund policy</PageLink>.</li>
          <li>If a renewal payment fails, the provider retries it for a short period. If it still fails, the account returns to the Free plan.</li>
          <li>We may change prices for future billing periods. We will tell you by email or on the Account page before the change applies to you, and you can cancel before it does.</li>
          <li>Access is delivered online. See <PageLink href="/shipping" navigate={navigate}>shipping and delivery</PageLink>.</li>
        </ul>
      </section>
      <section id="terms-use">
        <h2>Acceptable use</h2>
        <p>Do not use Toksnip to break the law or anyone’s rights; to process data you have no right to process; to attack, overload, probe or reverse-engineer the hosted service or get around its limits; to share or resell API keys outside your plan; or to send malware or abusive content. We may suspend or close an account that breaks these rules, and will tell you why unless the law or security prevents it.</p>
      </section>
      <section id="terms-content">
        <h2>Your content</h2>
        <p>You keep all rights in the text you send. You give Toksnip permission to process it only to provide the service to you. Prompts are not stored unless you choose Save to account; the <PageLink href="/privacy" navigate={navigate}>privacy notice</PageLink> explains what is stored and for how long. Use only text you have permission to process, and keep secrets and credentials out of prompts where you can.</p>
        <p>Third-party models, tokenizers, datasets and software are subject to their own licenses and terms.</p>
      </section>
      <section id="terms-results">
        <h2>Check results before you rely on them</h2>
        <p>Token counts depend on the tokenizer and request format. Compression can change meaning or remove instructions, and the risk check can miss important changes. Review the output, protected text and the model’s answers before relying on them. Published benchmark figures apply to their recorded settings and are not a promise of savings on your text.</p>
      </section>
      <section id="terms-availability">
        <h2>Availability and changes</h2>
        <p>We work to keep the hosted service available but do not guarantee uninterrupted service. Features, supported models and allowances can change. If we stop offering a paid plan, we will give reasonable notice and refund any unused prepaid period as described in the refund policy.</p>
      </section>
      <section id="terms-liability">
        <h2>Liability</h2>
        <p>The service is provided “as is” and “as available”. To the extent the law allows, Toksnip is not liable for indirect or consequential losses, lost profits or lost data, and its total liability for any claim is limited to the amount you paid Toksnip in the three months before the claim. Nothing in these terms limits rights that cannot be limited under applicable consumer protection law.</p>
      </section>
      <section id="terms-ending">
        <h2>Ending your use</h2>
        <p>You can stop using Toksnip and delete your account at any time on the Account page. Cancel any paid plan first. We may end or suspend access for a serious or repeated breach of these terms.</p>
      </section>
      <section id="terms-law">
        <h2>Governing law and disputes</h2>
        <p>These terms are governed by the laws of India. Courts {LEGAL_JURISDICTION ? `at ${LEGAL_JURISDICTION}` : "in India"} have jurisdiction, without removing any right you have to bring a claim where you live. Please contact us first; most problems can be solved by email.</p>
      </section>
      <section id="terms-changes">
        <h2>Changes to these terms</h2>
        <p>We may update these terms. The date at the top shows the latest version. For significant changes that affect paid plans, we will tell you in advance by email or on the Account page.</p>
      </section>
      <section id="terms-contact">
        <h2>Contact</h2>
        <p>Questions about these terms: <SupportContact />. See also <PageLink href="/contact" navigate={navigate}>Contact</PageLink> and <PageLink href="/support" navigate={navigate}>Support</PageLink>.</p>
      </section>
    </>
  );
}

function Refunds({ navigate }) {
  return (
    <>
      <Updated />
      <section id="refunds-cancel">
        <h2>Cancelling a plan</h2>
        <p>You can cancel a paid plan at any time from the Account page: choose <strong>Manage billing</strong> and cancel there. Cancelling stops future renewals. Your plan stays active until the end of the period you have already paid for, then the account returns to the Free plan. No cancellation fee is charged.</p>
      </section>
      <section id="refunds-eligible">
        <h2>When you get a refund</h2>
        <ul>
          <li><strong>First payment, within 7 days:</strong> if you are not satisfied with a new paid plan, ask for a refund within 7 days of your first payment for it and we will refund that payment in full.</li>
          <li><strong>Charged in error:</strong> duplicate charges, a charge after you cancelled, or a charge for the wrong plan are refunded in full.</li>
          <li><strong>Service not delivered:</strong> if the paid plan was not applied to your account and we cannot fix it, the payment is refunded in full.</li>
          <li><strong>Plan discontinued:</strong> if we stop a paid plan during a period you paid for, the unused part is refunded.</li>
        </ul>
        <p>Other renewals are not refunded for a partly used month, but cancelling stops the next one. This does not affect any refund rights you have under applicable law.</p>
      </section>
      <section id="refunds-how">
        <h2>How to ask for a refund</h2>
        <p>Email <SupportContact /> from your account’s email address with the payment date, the amount and, if you have it, the payment or subscription ID from your receipt. We reply within 2 business days.</p>
      </section>
      <section id="refunds-timing">
        <h2>When the money arrives</h2>
        <p>Approved refunds are issued to the original payment method within 5–7 business days of approval. Your bank, card issuer or UPI app may take a few more days to show it. Toksnip does not refund in cash or to a different account.</p>
      </section>
      <section id="refunds-questions">
        <h2>Questions</h2>
        <p>See the <PageLink href="/terms" navigate={navigate}>terms and conditions</PageLink> or <PageLink href="/contact" navigate={navigate}>contact us</PageLink>.</p>
      </section>
    </>
  );
}

function Shipping({ navigate }) {
  return (
    <>
      <Updated />
      <section id="shipping-digital">
        <h2>Digital service, nothing shipped</h2>
        <p>Toksnip is an online software service. No physical goods are shipped, and there are no shipping or delivery charges.</p>
      </section>
      <section id="shipping-delivery">
        <h2>How you receive what you buy</h2>
        <p>After a successful payment, the paid plan is applied to your Toksnip account automatically, usually within a minute and at most within 24 hours. You can see the plan, its monthly allowance and renewal date on the Account page, and use it through the website and with your API keys straight away. The payment provider emails a receipt to the address you used at checkout.</p>
      </section>
      <section id="shipping-problems">
        <h2>If your plan does not appear</h2>
        <p>If your plan is not active 24 hours after payment, email <SupportContact /> with the payment date and receipt. We will apply the plan or refund the payment under the <PageLink href="/refunds" navigate={navigate}>refund policy</PageLink>.</p>
      </section>
    </>
  );
}

function Contact({ navigate }) {
  const pending = !OPERATOR_NAME || !SUPPORT_EMAIL;
  return (
    <>
      <section id="contact-details">
        <h2>Contact details</h2>
        <dl className="info-details">
          <div><dt>Operator</dt><dd>{OPERATOR_NAME || "Pending"}</dd></div>
          <div><dt>Email</dt><dd>{SUPPORT_EMAIL ? <a href={`mailto:${SUPPORT_EMAIL}`}>{SUPPORT_EMAIL}</a> : "Pending"}</dd></div>
          {OPERATOR_ADDRESS && <div><dt>Address</dt><dd>{OPERATOR_ADDRESS}</dd></div>}
          {CONTACT_PHONE && <div><dt>Phone</dt><dd><a href={`tel:${CONTACT_PHONE.replace(/[^+\d]/g, "")}`}>{CONTACT_PHONE}</a></dd></div>}
        </dl>
        {pending && <p>Contact details for the hosted service are being finalised. Until then, use the <a href={`${REPOSITORY_URL}/issues`}>GitHub issue tracker</a> for technical questions, and never post personal or payment details there.</p>}
        <p>We reply within 2 business days.</p>
      </section>
      <section id="contact-topics">
        <h2>What to contact us about</h2>
        <ul>
          <li><strong>Billing, cancellations and refunds:</strong> include the payment date and receipt. See the <PageLink href="/refunds" navigate={navigate}>refund policy</PageLink>.</li>
          <li><strong>Privacy requests:</strong> see the <PageLink href="/privacy" navigate={navigate}>privacy notice</PageLink>.</li>
          <li><strong>Security issues:</strong> report them privately as described on the <PageLink href="/security" navigate={navigate}>Security</PageLink> page.</li>
          <li><strong>Setup help and bugs:</strong> see <PageLink href="/support" navigate={navigate}>Support</PageLink>. Never include API keys or private prompts.</li>
        </ul>
      </section>
    </>
  );
}

const pageContent = {
  ...discovery,
  "/start": {
    title: "Get started",
    description: "Make your Claude Code limit last longer, and fit more into your Claude or ChatGPT limit.",
    body: GetStarted,
    sections: [["start-limit", "Make your limit last"], ["start-try", "Try it in the browser"], ["start-good-at", "Good and bad at"], ["start-mcp", "Claude Code and Cursor"], ["start-api", "From your code"], ["start-feedback", "Feedback"]],
  },
  "/docs": {
    title: "Documentation",
    description: "Analyze, compress, benchmark, and connect Toksnip to compatible agent workflows through local MCP.",
    body: Documentation,
    sections: [["what-is-toksnip", "What Toksnip does"], ["analyze-prompt", "Analyze a prompt"], ["compress-prompt", "Compress a prompt"], ["read-benchmarks", "Read and run benchmarks"], ["api", "Use the API"], ["mac-shortcut", "Mac shortcut"], ["local-setup", "Run Toksnip locally"], ["mcp-direction", "Use in Claude, Cursor, VS Code"]],
  },
  "/download": {
    title: "Toksnip for Mac",
    description: "Press a shortcut in Claude, ChatGPT or any other app, see your prompt long and short side by side, and choose which one to use.",
    body: MacGuide, sections: macSections,
  },
  "/support": {
    title: "Support",
    description: "Find help with setup, report an issue, or ask a privacy question.",
    body: Support,
    sections: [["common-issues", "Common issues"], ["report-a-bug", "Report a bug"], ["private-inquiries", "Privacy questions"]],
  },
  "/privacy": {
    title: "Privacy notice",
    description: "How the Toksnip preview handles prompts, benchmark files, and local storage.",
    body: Privacy,
    legal: true,
    sections: [["prompt-processing", "Prompt processing"], ["device-storage", "Storage and retention"], ["downloading-files", "External downloads"], ["preview-scope", "Preview scope"], ["privacy-requests", "Contact and requests"]],
  },
  "/security": {
    title: "Security",
    description: "How Toksnip handles prompts, keys and payments, and how to report a vulnerability.",
    body: Security,
    sections: [["security-prompts", "Your prompts"], ["security-accounts", "Accounts and keys"], ["security-payments", "Payments"], ["security-engineering", "How it is built"], ["security-report", "Report a vulnerability"]],
  },
  "/terms": {
    title: "Terms and conditions",
    description: "The terms for using Toksnip and buying a paid plan: accounts, billing, acceptable use, liability and governing law.",
    body: Terms,
    legal: true,
    sections: [["terms-about", "About these terms"], ["terms-eligibility", "Accounts"], ["terms-service", "The service"], ["terms-plans", "Plans and renewal"], ["terms-use", "Acceptable use"], ["terms-content", "Your content"], ["terms-results", "Check results"], ["terms-availability", "Availability"], ["terms-liability", "Liability"], ["terms-ending", "Ending your use"], ["terms-law", "Governing law"], ["terms-changes", "Changes"], ["terms-contact", "Contact"]],
  },
  "/refunds": {
    title: "Cancellation and refund policy",
    description: "How to cancel a Toksnip plan, when you get a refund, and how long a refund takes.",
    body: Refunds,
    legal: true,
    sections: [["refunds-cancel", "Cancelling"], ["refunds-eligible", "When you get a refund"], ["refunds-how", "How to ask"], ["refunds-timing", "Timing"], ["refunds-questions", "Questions"]],
  },
  "/shipping": {
    title: "Shipping and delivery",
    description: "Toksnip is delivered online: how a paid plan reaches your account after payment.",
    body: Shipping,
    legal: true,
    sections: [["shipping-digital", "Digital service"], ["shipping-delivery", "Delivery"], ["shipping-problems", "If it does not appear"]],
  },
  "/contact": {
    title: "Contact us",
    description: "How to reach Toksnip about billing, refunds, privacy, security and support.",
    body: Contact,
    sections: [["contact-details", "Contact details"], ["contact-topics", "What to contact us about"]],
  },
};

export default function InfoPages({ path, navigate }) {
  const page = pageContent[path];

  useEffect(() => {
    const anchor = page?.sections.find(([id]) => window.location.hash === `#${id}`);
    if (anchor) document.getElementById(anchor[0])?.scrollIntoView();
  }, [page]);

  if (!page) return null;
  const Body = page.body;

  return (
    <article className="info-page" aria-labelledby="info-title">
      <header className="workspace-intro info-header">
        <h1 id="info-title">{page.title}</h1>
        <p>{page.description}</p>
      </header>
      {page.legal && (!OPERATOR_NAME || !SUPPORT_EMAIL) && (
        <p className="info-draft">Draft for local preview. Operator contact details are pending.</p>
      )}
      <div className="info-layout">
        <nav className="info-toc" aria-label="On this page">
          <h2>On this page</h2>
          <ul>{page.sections.map(([id, label]) => <li key={id}><a href={`#${id}`}>{label}</a></li>)}</ul>
        </nav>
        <div className="info-content"><Body navigate={navigate} /></div>
      </div>
    </article>
  );
}
