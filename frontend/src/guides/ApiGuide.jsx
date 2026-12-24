import { Code, PageLink } from "./GuideParts.jsx";

export const sections = [
  ["api-what", "What the API does"],
  ["api-key", "Get a key"],
  ["api-keep-safe", "Keep the key safe"],
  ["api-first-request", "Your first request"],
  ["api-code", "Python and JavaScript"],
  ["api-request", "Request fields"],
  ["api-reply", "Reply fields"],
  ["api-count", "Count and lint text"],
  ["api-limits", "Limits and allowance"],
  ["api-errors", "Errors and retries"],
  ["api-sdk", "Python SDK"],
  ["api-privacy", "What is stored"],
  ["api-practice", "Good practice"],
  ["api-schema", "Machine-readable schema"],
];

const th = { textAlign: "left", color: "var(--ink)", fontWeight: 600, padding: ".4rem .5rem", borderBottom: "1px solid var(--line)", verticalAlign: "top" };
const td = { textAlign: "left", color: "var(--muted)", padding: ".45rem .5rem", borderBottom: "1px solid var(--line)", verticalAlign: "top" };

/** Renders <code>, <strong> and <a href="#..."> written inside a plain string, so table cells can be short strings. */
function Rich({ text }) {
  return text.split(/(<code>.*?<\/code>|<strong>.*?<\/strong>|<a href="[^"]+">.*?<\/a>)/g).map((part, i) => {
    if (part.startsWith("<code>")) return <code key={i}>{part.slice(6, -7)}</code>;
    if (part.startsWith("<strong>")) return <strong key={i}>{part.slice(8, -9)}</strong>;
    const link = part.match(/^<a href="([^"]+)">(.*)<\/a>$/);
    if (link) return <a key={i} href={link[1]}>{link[2]}</a>;
    return part;
  });
}

/** A plain table that scrolls sideways on narrow screens. Cells are strings (with simple markup) or JSX. */
function Table({ head, rows, nowrap = [0] }) {
  const cell = (value) => (typeof value === "string" ? <Rich text={value} /> : value);
  return (
    <div style={{ overflowX: "auto", margin: ".8rem 0" }}>
      <table style={{ width: "100%", borderCollapse: "collapse", fontSize: ".88rem", lineHeight: 1.5 }}>
        <thead>
          <tr>{head.map((title) => <th key={title} style={th}>{title}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>{row.map((value, j) => <td key={j} style={nowrap.includes(j) ? { ...td, whiteSpace: "nowrap" } : td}>{cell(value)}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function ApiGuide({ navigate }) {
  return (
    <>
      <section id="api-what">
        <h2>What the API does</h2>
        <p>The API takes a piece of text and returns a shorter version. The reply also has token counts before and after, the risky items it removed, and any warnings. Use it from your own program, before you send a prompt to a model. Toksnip does not send your text to OpenAI, Anthropic or any other AI provider.</p>
        <p>Pick the tool that fits the job:</p>
        <dl className="info-details">
          <div><dt>Website</dt><dd>Try a prompt by hand on <PageLink href="/compress" navigate={navigate}>Compress</PageLink> or <PageLink href="/analyze" navigate={navigate}>Analyze</PageLink>.</dd></div>
          <div><dt>Mac app</dt><dd>Shorten selected text in any app with a shortcut. See <PageLink href="/download" navigate={navigate}>Mac app</PageLink>.</dd></div>
          <div><dt>API</dt><dd>Your own code sends text and gets the shorter text back. This page explains it.</dd></div>
          <div><dt>MCP server</dt><dd>Claude Code, Cursor or VS Code start Toksnip on your computer and ask it to count or shorten text. Nothing is sent to the hosted service. See <PageLink href="/mcp" navigate={navigate}>MCP setup</PageLink>.</dd></div>
        </dl>
        <p>Every address in this guide starts with <code>https://toksnip.vercel.app/api</code>. It answers directly and never redirects, which matters because many API clients do not follow redirects.</p>
        <Table
          head={["Method and path", "Key needed", "What it does"]}
          rows={[
            ["<code>POST /v1/compress</code>", "Yes", "Shortens text. This is the endpoint for your code."],
            ["<code>POST /tokenize</code>", "No", "Counts tokens with one or more tokenizers."],
            ["<code>POST /lint</code>", "No", "Lists extra spaces, filler, repeats and other patterns that cost tokens."],
            ["<code>GET /tokenizers</code>", "No", "Lists the tokenizer ids you can use."],
            ["<code>GET /health</code>", "No", "Returns <code>{\"status\": \"ok\"}</code> when the service is up."],
            ["<code>POST /compress</code>", "No", "The shortening the website uses. It is not counted against an API allowance, so build on <code>/v1/compress</code> instead."],
          ]}
        />
      </section>

      <section id="api-key">
        <h2>Get a key</h2>
        <ol>
          <li>Open <PageLink href="/account" navigate={navigate}>Account</PageLink>. Sign in, or choose <strong>Create account</strong> if you do not have one yet.</li>
          <li>Scroll to the <strong>API keys</strong> section. In <strong>Key name</strong>, type a name you will recognise, such as <code>laptop</code> or <code>CI</code>. The name can be up to 60 characters.</li>
          <li>Click <strong>Create key</strong>.</li>
          <li>The page shows a box that says <strong>Copy this key now. It is shown only once.</strong> Click <strong>Copy key</strong> and store it as described in the next section. Keys start with <code>tks_</code>.</li>
        </ol>
        <p>The page never shows the full key again. The list shows only the first characters (for example <code>tks_AbC12345…</code>), the date it was created and the date it was last used. If you lose a key, revoke it and create a new one.</p>
        <dl className="info-details">
          <div><dt>How many keys</dt><dd>An account can have up to 10 active keys. Creating an 11th returns an error: “You can have up to 10 active keys. Revoke one first.” Revoked keys do not count.</dd></div>
          <div><dt>Shared allowance</dt><dd>All keys on an account share one monthly allowance. See <a href="#api-limits">Limits and allowance</a>.</dd></div>
          <div><dt>Revoke a key</dt><dd>In the list under API keys, click <strong>Revoke</strong> next to the key. It stops working at once: the next request that uses it gets a 401 error.</dd></div>
        </dl>
      </section>

      <section id="api-keep-safe">
        <h2>Keep the key safe</h2>
        <p>Treat a key like a password. Anyone who has it can use your monthly allowance. Keep it on your own computer or on a server you control, and put it in an environment variable: a named value that your terminal or program can read. The examples in this guide read it from <code>TOKSNIP_API_KEY</code>.</p>
        <p><strong>Never</strong> put a key in code that runs in a web browser (anyone can open the page source and read it), in a mobile app, or in a repository. A repository keeps old versions of files, so deleting the key later does not remove it from the history. If a key was exposed, revoke it on the Account page first, then create a new one.</p>
        <p><strong>macOS (zsh, the default shell) or Linux (bash).</strong> Paste the key when asked, so it does not stay in your shell history:</p>
        <Code>{`read -rs "TOKSNIP_API_KEY?Paste your key: "   # zsh
export TOKSNIP_API_KEY
# In bash, use this line instead of the first one:
# read -rsp "Paste your key: " TOKSNIP_API_KEY`}</Code>
        <p>This lasts until you close the terminal. To keep it, create a file only you can read, then load it when a terminal starts:</p>
        <Code>{`touch ~/.toksnip_env && chmod 600 ~/.toksnip_env
nano ~/.toksnip_env`}</Code>
        <p>In the file, add one line: <code>export TOKSNIP_API_KEY="tks_paste_your_key_here"</code>. Save it, then add <code>source ~/.toksnip_env</code> to <code>~/.zshrc</code> (or <code>~/.bashrc</code> on Linux). Open a new terminal to use it. Check that the variable is set without printing the key:</p>
        <Code>{`echo \${#TOKSNIP_API_KEY}`}</Code>
        <p>A number greater than zero means it is set. Zero means it is empty.</p>
        <p><strong>Windows (PowerShell).</strong> For the current window only, type:</p>
        <Code>{`$env:TOKSNIP_API_KEY = Read-Host "Paste your key"`}</Code>
        <p>To keep it for future windows, open <strong>Start</strong>, search for <strong>Edit the environment variables for your account</strong>, click <strong>New</strong> under User variables, set the name to <code>TOKSNIP_API_KEY</code>, and paste the key as the value. Open a new PowerShell window afterwards. Check it with <code>$env:TOKSNIP_API_KEY.Length</code>, which prints a number and not the key.</p>
      </section>

      <section id="api-first-request">
        <h2>Your first request</h2>
        <p>This sends one short text with <code>method</code> set to <code>auto</code>, which lets Toksnip choose how to shorten it. The key goes in the <code>Authorization</code> header.</p>
        <p><strong>macOS or Linux (curl):</strong></p>
        <Code>{`curl https://toksnip.vercel.app/api/v1/compress \\
  -H "Authorization: Bearer $TOKSNIP_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"text": "Hi! Please could you kindly help me. The warehouse moved to Bristol in 2011 and has 340 employees. Thanks in advance.", "method": "auto"}'`}</Code>
        <p>The reply is JSON. This is a real reply from a test server, shortened. Your reply can differ in the <code>auto</code> block, which depends on how the server is set up:</p>
        <Code>{`{
  "compressed": "Could you help me. The warehouse moved to Bristol in 2011 and has 340 employees.",
  "segments": [
    {"kind": "removed", "text": "Hi! Please could"},
    {"kind": "added", "text": "Could"},
    {"kind": "kept", "text": " you"},
    {"kind": "removed", "text": " kindly"},
    {"kind": "kept", "text": " help me. The warehouse moved to Bristol in 2011 and has 340 employees."},
    {"kind": "removed", "text": " Thanks in advance."}
  ],
  "removed": ["Hi! Please could", "kindly", "Thanks in advance."],
  "tokens": {
    "gpt-4o": {"before": 28, "after": 20, "saved": 8, "saved_pct": 28.6},
    "llama": {"before": 35, "after": 27, "saved": 8, "saved_pct": 22.9}
  },
  "warnings": [],
  "auto": {"route": "rules", "reason": "The word-pruning route needs the ML model, which is not available here right now, so only rule cleanup was applied."},
  "receipt": {"id": "eeefeead-38ec-4b53-a09c-4d1242c7c93e", "original_sha256": "c30ee95e…", "compressed_sha256": "3ea7db5b…", "method": "auto", "route": "rules", "removed_spans": 3, "warnings": [], "engine_version": "0.2.1"}
}`}</Code>
        <p>The fields are explained in <a href="#api-reply">Reply fields</a>. The hashes are shortened here.</p>
        <p><strong>Windows (PowerShell):</strong> the same request. The body is encoded as UTF-8, so accented letters and other non-English text are sent correctly.</p>
        <Code>{`$body = @{ text = "Hi! Please could you kindly help me. The warehouse moved to Bristol in 2011 and has 340 employees. Thanks in advance."; method = "auto" } | ConvertTo-Json
$bytes = [System.Text.Encoding]::UTF8.GetBytes($body)
Invoke-RestMethod -Method Post -Uri "https://toksnip.vercel.app/api/v1/compress" -Headers @{ Authorization = "Bearer $env:TOKSNIP_API_KEY" } -ContentType "application/json" -Body $bytes`}</Code>
        <p>If the key is missing or wrong, the reply is a 401 error with a message such as <code>{"{\"detail\": \"This API key is not valid or was revoked.\"}"}</code>. See <a href="#api-errors">Errors and retries</a>.</p>
      </section>

      <section id="api-code">
        <h2>Python and JavaScript</h2>
        <p>Both examples send one text, wait up to 30 seconds, and retry when the server is busy (status 429 or 503). If Toksnip still cannot answer, they return the original text, so your program keeps working, and they print the reason. Set <code>query</code> when the text is a document and you have a question about it.</p>
        <p><strong>Python</strong> (3.9 or later, with <code>pip install requests</code>). Save it as <code>shorten.py</code>:</p>
        <Code>{`import os
import time

import requests

BASE_URL = os.getenv("TOKSNIP_BASE_URL", "https://toksnip.vercel.app/api")
API_KEY = os.environ["TOKSNIP_API_KEY"]


def shorten(text, query=None, attempts=3):
    """Return the shortened text. If Toksnip cannot give one, return the original text."""
    body = {"text": text, "method": "auto"}
    if query:
        body["query"] = query
    for attempt in range(1, attempts + 1):
        try:
            response = requests.post(
                f"{BASE_URL}/v1/compress",
                headers={"Authorization": f"Bearer {API_KEY}"},
                json=body,
                timeout=30,
            )
        except requests.RequestException as error:
            print(f"Toksnip could not be reached ({error}). Using the original text.")
            return text
        if response.status_code == 200:
            return response.json()["compressed"]
        if response.status_code in (429, 503) and attempt < attempts:
            time.sleep(int(response.headers.get("Retry-After", 2 ** attempt)))
            continue
        print(f"Toksnip answered {response.status_code}: {response.text}. Using the original text.")
        return text
    return text


if __name__ == "__main__":
    document = "Hi! Please could you kindly help me. The warehouse moved to Bristol in 2011 and has 340 employees. Thanks in advance."
    print(shorten(document, query="How many employees does the warehouse have?"))`}</Code>
        <p>Run it with <code>python3 shorten.py</code> on macOS or Linux, or <code>python shorten.py</code> on Windows. The output for the text above, from a test run, is:</p>
        <Code>{`Please could you kindly help me. The warehouse moved to Bristol in 2011 and has 340 employees.`}</Code>
        <p><strong>JavaScript</strong> (Node 18 or later; <code>fetch</code> is built in). Save it as <code>shorten.mjs</code> and run it with <code>node shorten.mjs</code>:</p>
        <Code>{`const BASE_URL = process.env.TOKSNIP_BASE_URL || "https://toksnip.vercel.app/api";
const API_KEY = process.env.TOKSNIP_API_KEY;

export async function shorten(text, { query, attempts = 3 } = {}) {
  if (!API_KEY) throw new Error("Set TOKSNIP_API_KEY first.");
  const body = { text, method: "auto", ...(query ? { query } : {}) };
  for (let attempt = 1; attempt <= attempts; attempt++) {
    let response;
    try {
      response = await fetch(\`\${BASE_URL}/v1/compress\`, {
        method: "POST",
        headers: { Authorization: \`Bearer \${API_KEY}\`, "Content-Type": "application/json" },
        body: JSON.stringify(body),
        signal: AbortSignal.timeout(30_000),
      });
    } catch (error) {
      console.warn(\`Toksnip could not be reached (\${error.message}). Using the original text.\`);
      return text;
    }
    if (response.ok) {
      const data = await response.json();
      return data.compressed;
    }
    if ((response.status === 429 || response.status === 503) && attempt < attempts) {
      const wait = Number(response.headers.get("Retry-After")) || 2 ** attempt;
      await new Promise((resolve) => setTimeout(resolve, wait * 1000));
      continue;
    }
    console.warn(\`Toksnip answered \${response.status}: \${await response.text()}. Using the original text.\`);
    return text;
  }
  return text;
}

const document = "Hi! Please could you kindly help me. The warehouse moved to Bristol in 2011 and has 340 employees. Thanks in advance.";
console.log(await shorten(document, { query: "How many employees does the warehouse have?" }));`}</Code>
        <p>Both examples send the key in the <code>Authorization</code> header, as the curl example does. The <code>TOKSNIP_BASE_URL</code> variable is optional; leave it unset to use the public address. The fields you can send are listed in <a href="#api-request">Request fields</a>.</p>
      </section>

      <section id="api-request">
        <h2>Request fields</h2>
        <p>The body is a JSON object. Only <code>text</code> is required. Send <code>Content-Type: application/json</code>; other content types are rejected with a 422 error.</p>
        <Table
          head={["Field", "Type", "Default", "Allowed values", "What it does"]}
          nowrap={[0, 2]}
          rows={[
            ["<code>text</code>", "string", "required", "1 to 300,000 characters, not empty", "The text to shorten. The whole request body is limited to 1,000,000 bytes (see Limits)."],
            ["<code>method</code>", "string", "<code>\"rules\"</code>", "rules, auto, logs, query, lm, question_lm, hybrid", "How to shorten the text. The methods table below explains each one. The default is rules, not auto."],
            ["<code>level</code>", "string", "<code>\"medium\"</code>", "light, medium, aggressive", "How much to remove. It changes the result for query, logs, auto and the model methods. It has no effect on rules."],
            ["<code>query</code>", "string", "<code>\"\"</code>", "Any text", "The question the text should answer. Required for query, question_lm and hybrid. Optional for auto, where it helps choose which sentences to keep."],
            ["<code>protected_spans</code>", "array of {start, end}", "<code>[]</code>", "Whole numbers; start 0 or more; end greater than start", "Character ranges that must stay exactly as written. See the example below."],
            ["<code>stable_prefix_chars</code>", "integer", "<code>0</code>", "0 up to the length of the text", "Keeps the first N characters unchanged. Use it for a fixed instruction that you send at the start of the text. See the example below."],
            ["<code>keep_risky</code>", "boolean", "<code>true</code>", "true or false", "Only the lm method reads it. It keeps words with numbers, names, negations and constraints. The other methods ignore it, so check the <code>lost</code> list in the reply."],
            ["<code>tokenizers</code>", "array of strings", "<code>[\"gpt-4o\", \"llama\"]</code>", "gpt-4o, openai-harmony, gpt-3.5-4, llama, qwen3, mistral-v3, bert, gpt2", "Which tokenizers count the tokens in the reply. An unknown id returns a 400 error. An empty list is accepted and returns no counts."],
          ]}
        />
        <p><strong>Methods.</strong> Each one takes the same body; the difference is what it removes.</p>
        <Table
          head={["Method", "What it does", "On the hosted service"]}
          rows={[
            ["<code>rules</code>", "Removes filler phrases such as “Please could you kindly”, repeated sentences and extra spaces.", "Yes"],
            ["<code>auto</code>", "Chooses a route for the text: logs, code, query, lm, rules, or skip (for maths, or text that would not get shorter). Sentences that give instructions and code are kept as written. The route used is in <code>auto.route</code>.", "Yes. Word pruning (lm) runs only when a model is available, so ordinary prompts may get rules only. Check <code>auto.route</code>."],
            ["<code>logs</code>", "Collapses repeated log lines and keeps every distinct warning and error line.", "Yes"],
            ["<code>query</code>", "Keeps the sentences that share the most words with <code>query</code> and drops the others. The reply counts the dropped passages in <code>sentences_removed</code>.", "Yes"],
            ["<code>lm</code>", "Removes the words that a small language model (DistilGPT-2) rates as predictable. Uses <code>keep_risky</code>.", "No. Returns 503 (see below)."],
            ["<code>question_lm</code>", "Like lm, but a Qwen 2.5 0.5B model reads <code>query</code> first and scores the words against it.", "No. Returns 503."],
            ["<code>hybrid</code>", "Keeps relevant sentences with the query method, then removes words with question_lm.", "No. Returns 503."],
          ]}
        />
        <p>The model methods need PyTorch and a model file. The hosted service is installed without PyTorch. When a request asks for lm, question_lm or hybrid, the code tries to load PyTorch, fails, and returns <code>503</code> with the message <code>Model-based compression needs: pip install -r requirements-ml.txt</code>. Retrying does not help. Use <code>rules</code>, <code>auto</code>, <code>query</code> or <code>logs</code> instead. On your own computer, these methods run once the ML packages in <code>requirements-ml.txt</code> are installed.</p>
        <p><strong>protected_spans</strong> lists character ranges that Toksnip must not change. Each range is an object with <code>start</code> (the position of the first character you protect) and <code>end</code> (the position just after the last one). Positions count from 0 and count characters, not bytes. In this example, <code>"Please kindly"</code> is 13 characters, so it runs from 0 to 13:</p>
        <Code>{`{
  "text": "Please kindly summarise the following report. Order code ACME-2041 must stay exactly as written. Thanks in advance.",
  "method": "rules",
  "protected_spans": [{"start": 0, "end": 13}]
}`}</Code>
        <p>The reply keeps <code>Please kindly</code>, so the compressed text starts with <code>Please kindly summarise the following report.</code>, and the protected count is <code>{"{\"total\": 1, \"intact\": 1}"}</code>. Without the span, the same text starts with <code>Summarise the following report.</code> If a range does not fit the text, the request still succeeds, but the reply has a <code>protected_span_out_of_range</code> warning, and that range protects less than you meant. JavaScript counts string positions in UTF-16 units, where some emoji and other symbols take two positions. If your text can contain them, compute the positions by counting characters in your own code.</p>
        <p><strong>stable_prefix_chars</strong> keeps the first N characters exactly as they are. Use it when you send a fixed instruction first, so the provider can reuse its cache for that part (see <a href="#api-practice">Good practice</a>). In this example the first line is 50 characters long:</p>
        <Code>{`{
  "text": "Please kindly answer from the context below only.\\nThe warehouse moved to Bristol in 2011. It has 340 employees. Thanks in advance. Please kindly note the Sundays rule.",
  "method": "rules",
  "stable_prefix_chars": 50
}`}</Code>
        <p>The reply keeps the first line whole, including <code>Please kindly</code>, and says so: <code>{"\"cache\": {\"stable_prefix_chars\": 50, \"prefix_intact\": true}"}</code>. Without the field, the same instruction becomes <code>Answer from the context below only.</code> A value larger than the text returns a 400 error; a negative value returns a 422 error.</p>
      </section>

      <section id="api-reply">
        <h2>Reply fields</h2>
        <p>A successful <code>/v1/compress</code> reply is a JSON object with the fields below. Some fields appear only in certain cases; the table says when.</p>
        <Table
          head={["Field", "Type", "What it means"]}
          nowrap={[0, 1]}
          rows={[
            ["<code>compressed</code>", "string", "The shortened text. It is the kept and added pieces of <code>segments</code>, joined in order."],
            ["<code>segments</code>", "array", "The whole text in order. Each item has <code>kind</code> (<code>kept</code>, <code>removed</code> or <code>added</code>) and <code>text</code>. Use it to show a before-and-after view."],
            ["<code>removed</code>", "array of strings", "The pieces that were removed."],
            ["<code>protected</code>", "object", "<code>total</code> counts the protected spans you sent, including the stable prefix. <code>intact</code> counts how many were kept exactly. The two are always equal; if they were not, the request would fail."],
            ["<code>lost</code>", "array", "Risky items that were removed, as <code>{\"token\": \"Sundays\", \"reason\": \"name\"}</code>. The reason is one of <code>negation</code>, <code>constraint</code>, <code>number or id</code>, <code>name or acronym</code> or <code>name</code>. Empty when nothing risky was removed. Read these before you use the result."],
            ["<code>meaning_changes</code>", "array", "Places where the meaning may have changed, as <code>{\"kind\": \"...\", \"text\": \"...\"}</code>. The kind is <code>who_or_what_removed</code> (a request about someone or something was removed) or <code>reference_without_context</code> (a kept sentence points to a removed one). When this list is not empty, the reply also has a <code>possible_meaning_change</code> warning with examples."],
            ["<code>tokens</code>", "object", "One entry per tokenizer, with <code>before</code>, <code>after</code>, <code>saved</code> and <code>saved_pct</code>. Counts are estimates; a model provider can count more tokens for its message format."],
            ["<code>unavailable_tokenizers</code>", "object", "Only when a tokenizer could not load on the server: its id and the reason. The other counts are still returned."],
            ["<code>warnings</code>", "array", "Each item has <code>code</code> and <code>message</code>, and sometimes <code>examples</code>. Codes include <code>protected_span_out_of_range</code>, <code>code_changed</code>, <code>functions_shortened</code>, <code>untested_language</code>, <code>aggressive_word_pruning</code>, <code>possible_meaning_change</code> and <code>risky_items_removed</code>."],
            ["<code>note</code>", "object", "Only when the text was already short and saved less than 3 percent: <code>{\"code\": \"already_lean\", \"message\": \"...\"}</code>. This is not a warning; nothing is wrong."],
            ["<code>cache</code>", "object", "Only when <code>stable_prefix_chars</code> is above 0: the number you sent, and <code>prefix_intact</code>, which is true when the start of the reply matches the start of your text."],
            ["<code>auto</code>", "object", "Only for <code>method: \"auto\"</code>. <code>route</code> is the route used (rules, query, lm, code, logs or skip), <code>reason</code> says why in plain words, and the rest describes what was locked and the detected language."],
            ["<code>sentences_removed</code>", "integer", "Only for the query route (method query, or auto choosing it): how many passages were dropped. Sentences next to each other count as one passage."],
            ["<code>latency_ms</code>", "number", "How long the server spent on the text."],
            ["<code>receipt</code>", "object", 'Included in every <code>/v1/compress</code> reply. It records the method, the route, how many spans were removed, the warning codes, and SHA-256 hashes of the text before and after, so you can later show which input gave which output. It never contains the text. See <a href="#api-privacy">What is stored</a>.'],
          ]}
        />
        <p>Here is a request with a question:</p>
        <Code>{`{
  "text": "Deliveries must not arrive on Sundays. The warehouse moved to Bristol in 2011 and has 340 employees. Revenue in 2019 was 4.2 million pounds. The office kitchen was repainted in spring.",
  "method": "query",
  "level": "aggressive",
  "query": "How many employees does the warehouse have?"
}`}</Code>
        <p>And its reply, shortened, from a test run:</p>
        <Code>{`{
  "compressed": "Deliveries must not arrive on Sundays. The warehouse moved to Bristol in 2011 and has 340 employees.",
  "lost": [
    {"token": "2019", "reason": "number or id"},
    {"token": "4.2", "reason": "number or id"}
  ],
  "meaning_changes": [],
  "warnings": [],
  "sentences_removed": 1
}`}</Code>
        <p>The <code>lost</code> list names the risky words that were in the sentences that were removed, so you can see what the cut took out.</p>
      </section>

      <section id="api-count">
        <h2>Count and lint text</h2>
        <p>These three endpoints do not need a key. They are the same ones the Analyze page uses. They count toward the rate limit described below.</p>
        <p><strong>GET /tokenizers</strong> lists the tokenizer ids and what each one is:</p>
        <Code>{`curl https://toksnip.vercel.app/api/tokenizers`}</Code>
        <Code>{`{"tokenizers": ["gpt-4o", "openai-harmony", "gpt-3.5-4", "llama", "qwen3", "mistral-v3", "bert", "gpt2"],
 "details": {"gpt-4o": {"label": "OpenAI GPT-5.x / GPT-4o (o200k_base)"}, "llama": {"label": "Llama-style comparison (TinyLlama 1.1B)"}}}`}</Code>
        <p><strong>POST /tokenize</strong> returns each token and the count, for the tokenizers you name. The text and the list of tokenizers must not be empty, and an unknown id returns a 400 error.</p>
        <Code>{`curl https://toksnip.vercel.app/api/tokenize \\
  -H "Content-Type: application/json" \\
  -d '{"text": "Hello, world!", "tokenizers": ["gpt-4o"]}'`}</Code>
        <Code>{`{"results": {"gpt-4o": {
  "tokens": [{"id": 13225, "text": "Hello"}, {"id": 11, "text": ","}, {"id": 2375, "text": " world"}, {"id": 0, "text": "!"}],
  "count": 4}}}`}</Code>
        <p>The <code>count</code> matches the <code>before</code> count that <code>/v1/compress</code> reports for the same text and tokenizer. This endpoint has no character limit of its own, only the 1,000,000-byte body limit.</p>
        <p><strong>POST /lint</strong> finds patterns that cost tokens and returns them with positions. Positions count characters from 0, as in <code>protected_spans</code>. This is a real reply:</p>
        <Code>{`curl https://toksnip.vercel.app/api/lint \\
  -H "Content-Type: application/json" \\
  -d '{"text": "Please please summarize this."}'`}</Code>
        <Code>{`{
  "flags": [
    {"kind": "filler", "start": 0, "end": 7, "text": "Please ", "message": "Filler phrase. The rule-based compressor removes it.", "tokens": 2, "wasted": 1},
    {"kind": "filler", "start": 7, "end": 14, "text": "please ", "message": "Filler phrase. The rule-based compressor removes it.", "tokens": 2, "wasted": 1}
  ],
  "flag_count": 2,
  "truncated": false,
  "tokens_wasted_estimate": 2,
  "tokenizer": "gpt-4o"
}`}</Code>
        <p>The <code>kind</code> is one of <code>whitespace</code>, <code>long_number</code>, <code>long_string</code>, <code>emoji</code>, <code>non_latin</code>, <code>filler</code> or <code>repeated</code>. <code>wasted</code> estimates the tokens the fix would save. At most 100 flags are returned; <code>truncated</code> is true when there were more.</p>
      </section>

      <section id="api-limits">
        <h2>Limits and allowance</h2>
        <p>These values are the defaults in the code. The operator of the service can change them, so check this page again before you depend on an exact number.</p>
        <Table
          head={["Limit", "Default", "What happens when you go over"]}
          rows={[
            ["Characters in one text", "300,000 characters (the website accepts 200,000)", "400 error: the text is too long. Send a shorter part."],
            ["Size of the whole request", "1,000,000 bytes", "413 error. Text in languages other than English takes more bytes per character, so 300,000 characters can exceed this. Split the text."],
            ["Time to compress one text", "25 seconds", "504 error: the text took too long. Send less text, or use the rules method."],
            ["Requests per minute", "60 requests in any 60 seconds, per IP address, across the public endpoints", "429 error with a Retry-After header of 60 seconds. The count is kept in memory on each server instance, so the real limit can vary."],
            ["Tokens in the monthly allowance, free plan", "2,000,000 input tokens a month", "429 error: the allowance is used up. Wait for the reset, or change plan."],
            ["Tokens in the monthly allowance, Pro plan", "50,000,000 input tokens a month", "The same 429 error at the higher limit."],
            ["Tokens in the monthly allowance, Team plan", "250,000,000 input tokens a month, shared by the team", "The same 429 error, worded “Your team's” allowance."],
            ["Active keys per account", "10", "409 error when creating another key. Revoke one first."],
            ["Flags returned by /lint", "100", "The reply sets <code>truncated</code> to true."],
          ]}
        />
        <p><strong>How the allowance works.</strong> Only successful <code>/v1/compress</code> calls count. The number counted is the <code>before</code> token count with the gpt-4o tokenizer, whatever method you use. The count resets at the start of each calendar month. Toksnip checks the allowance before it shortens a text, and refuses only when the month's total has already reached the limit. A single large request can therefore take you past the limit; the next request is refused. Every key on the account shares the same total.</p>
        <p>The Account page shows your plan, how much of the allowance you have used this month, and your savings, and it lists the plans and prices.</p>
      </section>

      <section id="api-errors">
        <h2>Errors and retries</h2>
        <p>Errors return a JSON object with a <code>detail</code> field. Read it: it usually says what to change. Every reply, including errors, has an <code>X-Request-ID</code> header. Include it if you report a problem.</p>
        <Table
          head={["Status", "Meaning", "What to do"]}
          rows={[
            ["<code>400</code>", "The request is well formed, but a value is not usable. Examples: empty text, text over 300,000 characters, an unknown tokenizer id, <code>query</code> missing for query, question_lm or hybrid, or <code>stable_prefix_chars</code> longer than the text.", "Fix the value named in <code>detail</code>. Do not retry the same request."],
            ["<code>401</code>", "No key was sent, the header is not <code>Authorization: Bearer tks_…</code>, the key does not start with <code>tks_</code>, or the key was revoked. The detail is either <code>Send an API key: Authorization: Bearer tks_...</code> or <code>This API key is not valid or was revoked.</code>", "Check the header and the key. If it was revoked or lost, create a new one on the Account page."],
            ["<code>409</code>", "Only when creating a key on the Account page: the account already has 10 active keys.", "Revoke a key you no longer use, then create a new one."],
            ["<code>413</code>", "The request body is over 1,000,000 bytes.", "Send less text, or split it into parts."],
            ["<code>422</code>", "A field has the wrong type or value: missing <code>text</code>, an unknown <code>method</code> or <code>level</code>, a negative <code>stable_prefix_chars</code>, a body that is not valid JSON, or a content type other than JSON.", "The detail names the field. Compare it with the request fields table."],
            ["<code>429</code>", "Too many requests in a minute (the detail is “Too many requests. Try again later.”, with a Retry-After header), or the monthly allowance is used up (the detail starts “This month's API allowance…”).", "For the minute limit, wait the number of seconds in Retry-After, then retry. For the allowance, do not retry until the reset or a plan change: the request will fail again."],
            ["<code>503</code>", "A service the request needs is not available. Examples: “Saved work is temporarily unavailable” (a short outage), “Saved work is not configured” (a server setup problem), a model method on the hosted service, or no tokenizer could load.", "For a short outage, retry with a wait. For a model method, use rules, auto, query or logs. If it stays broken, contact support."],
            ["<code>504</code>", "The text took longer than 25 seconds to compress. The detail is “This took too long. Try a shorter text, or the Rule-based method.”", "Send a shorter text, or use <code>rules</code>. Retrying the same text is unlikely to help."],
            ["<code>500</code>", "An unexpected error on the server.", "Retry once after a short wait. If it continues, send the X-Request-ID to support."],
          ]}
        />
        <p><strong>Retry advice.</strong> Retry only the errors that can clear on their own:</p>
        <ul>
          <li><strong>429 for the minute limit:</strong> wait the number of seconds in Retry-After (60), then send the request again. Spread requests out rather than sending them in bursts.</li>
          <li><strong>503:</strong> wait 2 seconds, then 4, and stop after three tries. The examples above do this.</li>
          <li><strong>Everything else</strong> (400, 401, 413, 422, 504 and the allowance 429): fix the request or the situation first. Sending the same request again returns the same error.</li>
        </ul>
        <p>When retries fail, a program can send the original text to the model instead. That costs more input tokens but keeps the answer correct, which the Python and JavaScript examples do.</p>
      </section>

      <section id="api-sdk">
        <h2>Python SDK</h2>
        <p>The <code>toksnip-sdk</code> package (version 0.2.0 on PyPI) wraps the OpenAI and Anthropic Python clients, so long user messages are shortened before they are sent. It has no dependencies and needs Python 3.9 or later.</p>
        <Code>{`pip install toksnip-sdk`}</Code>
        <p><strong>Use the hosted API.</strong> Create a key as described above. <code>Toksnip()</code> reads <code>TOKSNIP_API_KEY</code>; you can also pass <code>api_key=</code>. It uses the public address by default and waits up to 30 seconds per request.</p>
        <p><strong>Wrap an Anthropic client.</strong> Long user messages are shortened; system prompts are never touched:</p>
        <Code>{`from anthropic import Anthropic
from toksnip_sdk import Toksnip, wrap_anthropic

client = wrap_anthropic(Anthropic(), Toksnip())   # reads TOKSNIP_API_KEY
reply = client.messages.create(
    model="claude-sonnet-5-6",   # use a model name your account can access
    max_tokens=1024,
    system="You answer from the document only.",
    messages=[{"role": "user", "content": long_document + "\\n\\nWho signed it?"}],
)
print(client.toksnip_stats.as_dict())`}</Code>
        <p><strong>Wrap an OpenAI client.</strong> The same idea. It covers <code>chat.completions.create</code> and <code>responses.create</code>:</p>
        <Code>{`from openai import OpenAI
from toksnip_sdk import Toksnip, wrap_openai

client = wrap_openai(OpenAI(), Toksnip(), method="auto", level="medium")
reply = client.chat.completions.create(
    model="gpt-4o",
    messages=[{"role": "user", "content": long_document + "\\n\\nWho signed it?"}],
)
print(client.toksnip_stats.as_dict()["tokens_saved"])`}</Code>
        <p>Async clients (<code>AsyncOpenAI</code>, <code>AsyncAnthropic</code>) are supported the same way. Options such as <code>method</code>, <code>level</code>, <code>query</code> and <code>protected_spans</code> can be passed to <code>wrap_openai</code> or <code>wrap_anthropic</code>; they are sent to Toksnip with every request.</p>
        <dl className="info-details">
          <div><dt>What is shortened</dt><dd>Only text of at least <code>min_chars</code> characters (default 500) in messages whose role is in <code>roles</code> (default <code>("user",)</code>). System and developer messages are never changed.</dd></div>
          <div><dt>Cache-aware (default)</dt><dd>Providers cache the start of a request. The SDK shortens only the new turn: everything up to the last assistant message, and anything at or before an Anthropic <code>cache_control</code> marker, is left alone. Pass <code>cache_aware=False</code> to shorten earlier turns too.</dd></div>
          <div><dt>If Toksnip fails</dt><dd>The original text is sent and the error is recorded in <code>toksnip_stats.errors</code>. Pass <code>on_error="raise"</code> to stop with a <code>ToksnipError</code> instead.</dd></div>
          <div><dt>Stats</dt><dd><code>toksnip_stats</code> counts calls, shortened texts, tokens before and after, cached tokens and an estimated dollar saving. The dollar figures use approximate list prices and are only estimates.</dd></div>
        </dl>
        <p><strong>Shorten on your own computer.</strong> This installs the engine too, so nothing is sent to Toksnip and no key is needed:</p>
        <Code>{`pip install "toksnip-sdk[local]"`}</Code>
        <Code>{`from toksnip_sdk import LocalToksnip, wrap_openai
from openai import OpenAI

client = wrap_openai(OpenAI(), LocalToksnip())`}</Code>
        <p><strong>The proxy: no code changes.</strong> <code>toksnip-proxy</code> runs on your computer and forwards requests to the real providers, shortening user messages on the way. Your provider key stays with each request, and the proxy does not store or log it. By default it listens on 127.0.0.1, so only your computer can reach it.</p>
        <Code>{`pip install toksnip toksnip-sdk      # the engine lets the proxy shorten on this machine
toksnip-proxy                        # http://127.0.0.1:8787
export OPENAI_BASE_URL=http://127.0.0.1:8787/openai/v1
export ANTHROPIC_BASE_URL=http://127.0.0.1:8787/anthropic`}</Code>
        <p>Programs that read those variables then send shortened prompts. Check the savings at <code>http://127.0.0.1:8787/toksnip/stats</code>. Without the <code>toksnip</code> package, the proxy needs <code>TOKSNIP_API_KEY</code> and uses the hosted API. <code>--hosted</code> makes it use the hosted API even when the engine is installed; it also needs the key.</p>
        <dl className="info-details">
          <div><dt>Options</dt><dd><code>--port</code> (default 8787), <code>--host</code>, <code>--hosted</code>, <code>--method</code> (default auto), <code>--level</code>, <code>--min-chars</code> (default 500), <code>--roles</code> (default user), <code>--no-cache-aware</code>, <code>--audit-log FILE</code> and <code>--quiet</code>. There is no <code>--local</code> option: the proxy uses the local engine whenever the toksnip package is installed.</dd></div>
          <div><dt>Only user messages change</dt><dd>On the OpenAI chat, OpenAI responses and Anthropic messages routes, only the prompt text of user messages is changed. Other endpoints, streaming replies and errors pass through unchanged.</dd></div>
        </dl>
        <p><strong>Audit log.</strong> <code>audit_log="toksnip-audit.jsonl"</code> (or <code>--audit-log</code>) appends one JSON line for each shortened text, on your computer. Each line has the time, model, method, token counts, warning codes, SHA-256 hashes of the text before and after, and the <strong>removed text itself</strong>. Protect that file like the original prompts.</p>
        <p>The package source and README are in the repository under <a href="https://github.com/Aryan-Arora/prompttoken/tree/main/sdk/python">sdk/python</a>.</p>
      </section>

      <section id="api-privacy">
        <h2>What is stored</h2>
        <p>The text you send is processed in memory to produce the reply, and the API does not save it. The hosted service runs on Vercel, so requests pass through that hosting while they are processed. The full notice is on the <PageLink href="/privacy" navigate={navigate}>privacy page</PageLink>.</p>
        <dl className="info-details">
          <div><dt>Stored for each counted call</dt><dd>When a call counts toward the allowance: your account, the key used, the time, the method and route, the token counts before and after, the number of removed spans, the warning codes, the engine version, and the receipt hashes. The text is not stored; the receipt keeps only SHA-256 hashes of the text before and after.</dd></div>
          <div><dt>Stored for each key</dt><dd>The name you gave it, its first characters, a hash of the key (not the key itself), and the created, last-used and revoked dates.</dd></div>
          <div><dt>Server logs</dt><dd>Each request is logged with its request ID, route, status and duration. The request body is not logged.</dd></div>
          <div><dt>Hashes</dt><dd>A hash of a short or guessable text can be checked by guessing the text. Keep receipts private when their text is sensitive.</dd></div>
          <div><dt>Deleting your account</dt><dd>Deletes saved items, usage counts and API keys. A paid plan must be cancelled first.</dd></div>
          <div><dt>Separate scoring server</dt><dd>The operator can set up a separate server that scores words for the word-pruning method. If one is set up, the text is sent to that server. It is run by Toksnip, not by a model provider.</dd></div>
          <div><dt>When you run it yourself</dt><dd>With the local engine, prompts stay on your computer. The proxy forwards each request to the provider you chose. The audit log stays on your computer.</dd></div>
        </dl>
        <p>Do not send secrets, passwords or personal data you would not want processed on a server, even though the text is not kept.</p>
      </section>

      <section id="api-practice">
        <h2>Good practice</h2>
        <ul>
          <li><strong>Read the result before you use it.</strong> Check <code>lost</code>, <code>meaning_changes</code> and <code>warnings</code>. A removed number, name or negation can change the answer. Use <code>light</code> when in doubt.</li>
          <li><strong>Measure on your own work.</strong> The token counts show how much smaller the text became, not whether the answer is still good. Take a set of your real prompts, send each one with and without shortening to the model you use, and compare the answers. The <PageLink href="/research" navigate={navigate}>research page</PageLink> describes the measurements.</li>
          <li><strong>Keep instructions intact.</strong> Put instructions in the system message, which the SDK never shortens, or protect them with <code>protected_spans</code>. The <code>auto</code> method also keeps sentences that give instructions.</li>
          <li><strong>Use the query for documents.</strong> A question lets Toksnip keep the sentences that matter. Use the words the document itself uses; a question with different words may drop the sentences you need.</li>
          <li><strong>Be careful with code and maths.</strong> Auto skips maths problems. For code, it keeps most of it as written, but JSON spacing, stack frames and diff context can change, and at the aggressive level functions the prompt does not mention are cut to their signature. Check the reply's warnings, and do not shorten code you will run without reading it.</li>
          <li><strong>Use prompt caching.</strong> Providers reuse their cache when the start of a request matches an earlier one. Keep the instructions first and unchanged, send <code>stable_prefix_chars</code> with their length, and check that <code>cache.prefix_intact</code> is true. A change in the first characters of a request means the cache is not used.</li>
          <li><strong>Keep the key out of the text.</strong> Never include the key in a prompt, a log, or a reply you save.</li>
        </ul>
      </section>

      <section id="api-schema">
        <h2>Machine-readable schema</h2>
        <p>The full description of the endpoints and fields, in OpenAPI format, is public:</p>
        <ul>
          <li><a href="https://toksnip.vercel.app/api/openapi.json">toksnip.vercel.app/api/openapi.json</a>, for code generators and API tools.</li>
          <li><a href="https://toksnip.vercel.app/api/docs">toksnip.vercel.app/api/docs</a>, an interactive page. Use a test key on it, not your main one.</li>
        </ul>
        <p>The schema also lists the account endpoints the website uses. Those need a website sign-in and do not accept API keys. This guide covers the endpoints that accept keys, and the public ones.</p>
      </section>
    </>
  );
}
