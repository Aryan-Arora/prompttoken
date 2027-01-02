import { useState } from "react";
import { CLAUDE_MCP_COMMAND, REPOSITORY_URL, SETUP_COMMAND } from "./brand.js";
import { EXAMPLES } from "./examples.js";
import examples from "./sampleOutputs.json";
import study from "./measurements.json";
import comparison from "./headroomComparison.json";
import CopyButton from "./CopyButton.jsx";
import { extraRoom } from "./room.js";
import "./Discovery.css";

const number = value => value.toLocaleString("en-US");
const percent = value => (100 * value).toFixed(1) + "%";

function Choice({ label, options, selected, choose }) {
  return (
    <div className="study-options" role="group" aria-label={label}>
      {Object.entries(options).map(([id, text]) =>
        <button type="button" key={id} aria-pressed={selected === id} onClick={() => choose(id)}>{text}</button>
      )}
    </div>
  );
}

function Snippet({ text }) {
  return <div className="info-example"><pre><code>{text}</code></pre><CopyButton key={text} text={text} /></div>;
}

function LogGuide({ navigate }) {
  const [view, setView] = useState("compressed");
  const raw = EXAMPLES.find(example => example.id === "logs").text;
  const { before, after, compressed } = examples.logs;
  const events = compressed.split("\n").filter(line => /\b(WARN|ERROR)\b/.test(line)).join("\n");
  const sample = { original: raw, compressed, events }[view];
  return (
    <>
      <section id="compare-log">
        <h2>What survives a shorter log?</h2>
        <p>In this synthetic 56-line server log, Toksnip groups repeated requests and inserts omission markers. The slow query and the failed payment remain visible. Compare the lines before you send the result to a model.</p>
        <dl className="study-counts">
          <div><dt>Original</dt><dd>{number(before)}</dd></div>
          <div><dt>Compressed</dt><dd>{number(after)}</dd></div>
          <div><dt>Saved</dt><dd>{percent(1 - after / before)}</dd></div>
        </dl>
        <p>Input tokens counted with GPT-4o’s o200k_base tokenizer. Auto at Medium.</p>
        <Choice label="Inspect sample log" options={{ compressed: "Compressed", original: "Original", events: "Warnings & errors" }} selected={view} choose={setView} />
        <div className="study-log" key={view} role="region" tabIndex={0} aria-label="Sample log lines">
          <pre><code>{sample.split("\n").map((line, i) =>
            <span key={i} className={/\b(WARN|ERROR)\b/.test(line) ? "study-alert" : undefined}>{line}{"\n"}</span>
          )}</code></pre>
        </div>
        <p role="status">{view === "events" ? "Filtered view of the compressed result. The totals above cover the entire log." : "Showing the " + view + " log."}</p>
        <p><a className="study-action" href="/compress?example=logs" onClick={navigate}>Run this log in the editor</a></p>
      </section>
      <section id="review-log">
        <h2>How do I check a compressed log?</h2>
        <ol>
          <li>Search for <code>2384ms</code> and <code>502</code> in both views. Compare the timestamp, endpoint and retry count.</li>
          <li>Look at the lines around each marker. A change in a routine request can matter even when its log level is INFO.</li>
          <li>Protect any line that must stay exact in the <a href="/compress" onClick={navigate}>compressor</a>. Keep the raw log for investigation.</li>
        </ol>
        <p>Repetition determines the savings. Across eight fixed LogHub samples, Medium saved 1.2% to 94.2% of input tokens. The tests measured preservation of distinct warnings and errors. They did not measure whether a model diagnosed the problem. <a href="/research#logs" onClick={navigate}>Compare the eight samples</a>, or see <a href="/rtk-vs-headroom#same-logs" onClick={navigate}>Toksnip and Headroom on the same logs</a>, and <a href="/grep-vs-log-compression" onClick={navigate}>how grep and tail compare</a>.</p>
      </section>
      <section id="private-logs">
        <h2>Can I process a log locally?</h2>
        <p>Yes. Remove secrets and identifiers first. The web compressor sends submitted text to the configured API. The <a href="/mcp" onClick={navigate}>local MCP server</a> can read a file in an allowed folder and return a shorter result to the host. The host may send that result to its model. Compression does not redact secrets.</p>
        <p>If your logs are in Loki or Datadog, <a href="/connect-logs" onClick={navigate}>fetch them directly</a> instead of saving a file first.</p>
      </section>
    </>
  );
}

function SourceLinks({ run }) {
  return <p className="study-links"><a href={run.results}>Source results</a><a href={run.method}>Evaluation code</a></p>;
}

const CHECK_COMMAND = "uv run https://toksnip.com/check-savings.py";

function Research({ navigate }) {
  const { logs, prompts, mcp } = study;
  const { total, rows } = comparison; // the same eight logs, counted with the released package
  const saved = rows.map(row => row.toksnip.saved_pct);
  return (
    <>
      <section id="check">
        <h2>Check the savings yourself</h2>
        <p>There is no single number for every text. On eight public logs, Toksnip removed {total.toksnip.saved_pct}% of all tokens, but each log ranged from {Math.min(...saved)}% to {Math.max(...saved)}%. We improved Toksnip on these same logs, so your own files are the better test.</p>
        <h3>Repeat our log test</h3>
        <Snippet text={CHECK_COMMAND} />
        <p>It needs <a href="https://docs.astral.sh/uv/getting-started/installation/">uv</a>. It downloads the logs from GitHub, shortens them on your computer and should end with {number(total.tokens)} → {number(total.toksnip.tokens)} tokens. It counts with OpenAI’s own tokenizer and looks for lost error lines with a plain word list. <a href="/check-savings.py">Read the script</a>.</p>
        <h3>Measure your own file</h3>
        <Snippet text={CHECK_COMMAND + " app.log"} />
        <p>The command uploads nothing. For a document, add <code>--question "…"</code>. Without a terminal, paste your text into the <a href="/compress" onClick={navigate}>compressor</a>, which sends it to our server, then count both versions in <a href="https://platform.openai.com/tokenizer">OpenAI’s tokenizer</a>.</p>
        <h3>Is the answer still as good?</h3>
        <p>A token count can’t tell you. Open two new chats with the model you use, ask the same question with the original in one and the shorter text in the other, and compare the answers. Try a few questions where you already know the answer.</p>
      </section>
      <section id="prompts">
        <h2>Does shortening a prompt hurt instruction following?</h2>
        <p>It can. Medium word pruning cut token use by 34.6% but reduced the fraction of instructions followed from 49.1% to 40.4%. With light LLMLingua-2 pruning, the confidence interval includes both a loss and a gain.</p>
        <p>{prompts.dataset} · {prompts.n} held-out prompts · seed {prompts.seed} · {prompts.answerModel} · {prompts.date}</p>
        <div className="study-grid" tabIndex={0} role="region" aria-label="Prompt method comparison">
          <table>
            <caption>Instruction following with 95% confidence intervals for retention</caption>
            <thead><tr><th scope="col">Method</th><th scope="col">Tokens saved</th><th scope="col">Followed</th><th scope="col">Retained [95% CI]</th></tr></thead>
            <tbody>
              <tr><th scope="row">Original</th><td>0%</td><td>{percent(prompts.baseline)}</td><td>Baseline</td></tr>
              {prompts.rows.map(row => <tr key={row.id}>
                <th scope="row">{row.name}</th><td>{row.savedPct.toFixed(1)}%</td><td>{percent(row.score)}</td>
                <td>{percent(row.retained)} <span>[{row.retainedCI95.map(percent).join("–")}]</span></td>
              </tr>)}
            </tbody>
          </table>
        </div>
        <p>Retention divides each score by the original score. The intervals use 2,000 paired bootstrap resamples. This selection compares research methods on one small model. It cannot establish quality for a single prompt, another model or the hosted Auto setting.</p>
        <SourceLinks run={prompts} />
      </section>
      <section id="logs">
        <h2>Why do log savings vary?</h2>
        <p>Repeated Spark events compress readily. The OpenSSH sample contained less repetition. Each row covers a fixed sample of 2,000 LogHub lines. Medium lost no distinct warning or error messages across these eight samples.</p>
        <div className="study-grid" tabIndex={0} role="region" aria-label="Log compression by system">
          <table>
            <caption>Input tokens saved relative to each original log · {logs.date}</caption>
            <thead><tr><th scope="col">System</th><th scope="col">Original tokens</th><th scope="col">Light</th><th scope="col">Medium</th></tr></thead>
            <tbody>{logs.rows.map(row => <tr key={row.name}>
              <th scope="row">{row.name}</th><td>{number(row.tokens)}</td><td>{row.lightSavedPct}%</td><td>{row.mediumSavedPct}%</td>
            </tr>)}</tbody>
          </table>
        </div>
        <p>These samples informed development. The range describes the observed inputs. No answer model, sampling seed or confidence interval applies to these fixed counts. <a href="/log-compressor" onClick={navigate}>Inspect a synthetic log</a>.</p>
        <SourceLinks run={logs} />
      </section>
      <section id="mcp">
        <h2>How many tokens did local file reading save?</h2>
        <p>Across eight logs, one test run and one handbook question, raw file text totaled <strong>{number(mcp.total.without_tool)} tokens</strong>. Tool arguments and replies totaled <strong>{number(mcp.total.with_tool)} tokens</strong>. The difference was {mcp.total.saved_pct}% across the combined inputs, so large files weigh more heavily.</p>
        <p>This comparison excludes the tool description, about 300 tokens per conversation in the test. Short files may cost more through a tool. These fixed counts have no sampling interval, seed or answer model. <a href="/mcp" onClick={navigate}>Set up the MCP server</a>.</p>
        <SourceLinks run={mcp} />
      </section>
      <section id="data">
        <h2>Reproduce the comparisons</h2>
        <p>The experiments use {study.tokenizer}. The links above pin the code and results to a repository revision. The download includes aggregate measurements and source links. It excludes raw prompts and log contents. Obtain LogHub data separately under its terms.</p>
        <p><a className="study-action" href="/measurements.json" download>Download results as JSON</a></p>
        <p><a href={REPOSITORY_URL + "/blob/main/docs/evidence.md"}>Read the full evaluation notes</a> or <a href="/benchmarks" onClick={navigate}>explore saved runs and baselines</a>.</p>
      </section>
    </>
  );
}

function LimitGuide({ navigate }) {
  const { rows, total } = study.mcp;
  return (
    <>
      <section id="what-counts">
        <h2>What uses up a Claude Code limit?</h2>
        <p>Mostly context. Claude Code sends the full conversation with every request, including the files and logs it has read. Earlier text is re-read from a cache at a lower rate, but <a href="https://code.claude.com/docs/en/costs">it still counts</a>. A long log read early in a session is paid for again on each later turn.</p>
        <p>Run <code>/usage</code> in Claude Code to see how much of your plan you have used and what used it. In a long session, <a href="/claude-code-compact" onClick={navigate}><code>/compact</code></a> replaces the history with a summary. <a href="/claude-code-codex-tokens" onClick={navigate}>How Claude Code and Codex compare</a>.</p>
      </section>
      <section id="shorter-files">
        <h2>Read long files through Toksnip</h2>
        <p>Toksnip’s local MCP server reads a file on your computer and gives Claude Code a shorter version. Repeated log lines are grouped, and every distinct warning and error stays.</p>
        <Snippet text={SETUP_COMMAND} />
        <p>It connects Claude Code, Codex and Cursor. Then ask, for example, “Read logs/app.log with Toksnip and tell me why the payments failed.” For Cursor and other tools, see <a href="/mcp" onClick={navigate}>MCP setup</a>.</p>
      </section>
      <section id="measured-room">
        <h2>How much more room did it make?</h2>
        <p>Across these ten files, {number(total.without_tool)} tokens became {number(total.with_tool)}: {total.saved_pct}% fewer, or {extraRoom(total.without_tool, total.with_tool)} for the same files.</p>
        <div className="study-grid" tabIndex={0} role="region" aria-label="Tokens per file with and without Toksnip">
          <table>
            <caption>Tokens to read each file · {study.tokenizer}</caption>
            <thead><tr><th scope="col">File</th><th scope="col">Direct</th><th scope="col">With Toksnip</th><th scope="col">More room</th></tr></thead>
            <tbody>{rows.map(row => <tr key={row.input}>
              <th scope="row">{row.input}</th><td>{number(row.without_tool)}</td><td>{number(row.with_tool)}</td>
              <td>{extraRoom(row.without_tool, row.with_tool).replace(" more room", "")}</td>
            </tr>)}</tbody>
          </table>
        </div>
        <p>“More room” is for the file itself. Your plan also counts the rest of the conversation, Claude’s replies and about 300 tokens for the tool descriptions, so your whole limit stretches by less. Claude’s own tokenizer counts differently. Anthropic does not publish limits in tokens, so we can’t say how many extra messages you would get.</p>
        <p>These are fixed counts of ten files. They do not measure how well a model answers from the shorter version. <a href="/research#mcp" onClick={navigate}>Read the method</a>.</p>
        <SourceLinks run={study.mcp} />
      </section>
      <section id="other-habits">
        <h2>What helps without Toksnip</h2>
        <p>Anthropic’s own advice costs nothing and may save you more:</p>
        <ul>
          <li>Use <code>/clear</code> when you switch to unrelated work.</li>
          <li>Pick a lighter model with <code>/model</code> for simple tasks.</li>
          <li>Keep <code>CLAUDE.md</code> short. It loads at the start of every session.</li>
          <li>Name the file or function you mean, so Claude reads less.</li>
        </ul>
        <p>See <a href="https://code.claude.com/docs/en/costs#reduce-token-usage">Reduce token usage</a> in the Claude Code documentation.</p>
      </section>
      <section id="limit-caveats">
        <h2>When Toksnip will not help</h2>
        <p>Short prompts have little to cut. Source files stay as they are unless you ask for Aggressive and name a function. Logs with few repeated lines barely shrink: the OpenSSH log above is an example. Pasting a chat message into Claude Code first and compressing it afterwards saves nothing, because the original was already sent.</p>
        <p>Toksnip is independent and not affiliated with Anthropic.</p>
      </section>
    </>
  );
}

function McpGuide({ navigate }) {
  const [install, setInstall] = useState("uvx");
  const viaUv = install === "uvx";
  const command = viaUv ? { command: "uvx", args: ["--from", "toksnip", "toksnip-mcp"] } : { command: "toksnip-mcp" };
  const json = JSON.stringify({ mcpServers: { toksnip: command } }, null, 2);
  return (
    <>
      <section id="setup">
        <h2>Where does compression happen?</h2>
        <p>Claude Code, Cursor or another MCP host starts Toksnip as a local process. Ask it to read a file through <code>read_file_compressed</code> before pasting the file into chat. Compressing a message after you send it cannot recover tokens already spent.</p>
        <p>Quickest: one command connects Claude Code, Codex and Cursor, then shows the saving on a sample log. It needs <a href="https://docs.astral.sh/uv/getting-started/installation/">uv</a>.</p>
        <Snippet text={SETUP_COMMAND} />
        <p>To add Toksnip to one host by hand instead, choose how the host starts it.</p>
        <Choice label="Installation method" options={{ uvx: "Run with uvx", pip: "Install with pip" }} selected={install} choose={setInstall} />
        {viaUv ? <p>Install <a href="https://docs.astral.sh/uv/getting-started/installation/">uv</a>. The first run fetches <a href="https://pypi.org/project/toksnip/">Toksnip from PyPI</a> and its dependencies.</p> : <><p>Use Python 3.11 or later. Make sure your MCP host can find the installed executable.</p><Snippet text="python -m pip install toksnip" /></>}
      </section>
      <section id="claude-code">
        <h2>Claude Code</h2>
        <p>Run this in your project directory, then check the server with <code>claude mcp get toksnip</code>.</p>
        <Snippet text={viaUv ? CLAUDE_MCP_COMMAND : "claude mcp add toksnip -- toksnip-mcp"} />
      </section>
      <section id="cursor">
        <h2>Cursor and Claude Desktop</h2>
        <p>In Cursor, use <code>.cursor/mcp.json</code> for the project or <code>~/.cursor/mcp.json</code> for your account. In Claude Desktop, open Settings → Developer → Edit Config. Merge the Toksnip entry into any existing servers.</p>
        <Snippet text={json} />
      </section>
      <section id="vscode">
        <h2>VS Code</h2>
        <p>Add this server to <code>.vscode/mcp.json</code> in the project.</p>
        <Snippet text={JSON.stringify({ servers: { toksnip: { type: "stdio", ...command } } }, null, 2)} />
      </section>
      <section id="verify">
        <h2>How do I verify it works?</h2>
        <p>Restart the host if needed. Try this request with a synthetic prompt.</p>
        <Snippet text="Use Toksnip to preview a shorter version of “Please kindly summarize the report in order to save time.” Show me the original and final token counts. Wait for my approval." />
        <p>Check that the host lists <code>list_tokenizers</code>, <code>analyze_prompt</code> and <code>compress_prompt</code>. If startup fails, check the executable path and the host’s working directory.</p>
        <p>Toksnip cannot monitor typing, paste into chat or submit a prompt. Your host controls tool permissions and can send returned text to its model. Use a dedicated project folder, review file access and exclude secrets. Some tokenizers download vocabulary files on first use.</p>
        <p><a href="/research#mcp" onClick={navigate}>See measured file-reading costs</a> or <a href="/docs#mcp-direction" onClick={navigate}>review the tool reference</a>.</p>
      </section>
    </>
  );
}

const LOG_SOURCES = {
  loki: {
    label: "Grafana Loki",
    env: `export LOKI_URL=https://logs-prod-012.grafana.net
export LOKI_USER=123456
export LOKI_PASSWORD=your-access-policy-token`,
    run: `uvx --from toksnip toksnip-logs loki --query '{app="api"}' --since 1h > incident.txt`,
    names: ["LOKI_URL", "LOKI_USER", "LOKI_PASSWORD"],
    ask: "Use Toksnip to fetch the last hour of {app=\"api\"} from Loki and tell me why payments failed.",
  },
  datadog: {
    label: "Datadog",
    env: `export DD_API_KEY=your-api-key
export DD_APP_KEY=your-application-key
export DD_SITE=datadoghq.com`,
    run: "uvx --from toksnip toksnip-logs datadog --query 'service:api' --since 1h > incident.txt",
    names: ["DD_API_KEY", "DD_APP_KEY", "DD_SITE"],
    ask: "Use Toksnip to fetch the last hour of service:api from Datadog and tell me why payments failed.",
  },
  other: {
    label: "Kubernetes and files",
    run: `kubectl logs deploy/api --since=1h | uvx --from toksnip toksnip-logs file - > incident.txt

uvx --from toksnip toksnip-logs file app.log > incident.txt`,
  },
};

function ConnectLogs({ navigate }) {
  const [source, setSource] = useState("loki");
  const { env, run, names, ask } = LOG_SOURCES[source];
  const options = Object.fromEntries(Object.entries(LOG_SOURCES).map(([id, { label }]) => [id, label]));
  return (
    <>
      <section id="fetch">
        <h2>Fetch and shorten logs in your terminal</h2>
        <p>You need <a href="https://docs.astral.sh/uv/getting-started/installation/">uv</a>, which runs Toksnip without a separate install. The commands are for macOS and Linux shells.</p>
        <Choice label="Where your logs are" options={options} selected={source} choose={setSource} />
        {env && <>
          <h3>1. Set your credentials</h3>
          {source === "loki"
            ? <p>In Grafana Cloud, open your stack and choose Details on the Loki card for the URL and user. The password is an access policy token with the <code>logs:read</code> scope. For your own Loki, set <code>LOKI_URL</code> and only the login it needs: a user and password, or <code>LOKI_TOKEN</code>.</p>
            : <p>Create an API key and an application key in Datadog. The application key needs the <code>logs_read_data</code> permission. Change <code>DD_SITE</code> if your account is on another site, such as <code>datadoghq.eu</code>.</p>}
          <Snippet text={env} />
        </>}
        <h3>{env ? "2. Fetch the logs" : "Shorten the output"}</h3>
        <Snippet text={run} />
        <p>The shorter log is saved in <code>incident.txt</code>. The terminal shows the token count before and after. Attach the file to your chat, or open it in your coding assistant.</p>
        {env && <p>Leave error filters out of the query. Toksnip groups the routine lines and keeps the lines around each error, which often show the cause. It fetches up to 5,000 lines; add <code>--limit</code> for more, if your service allows it.</p>}
      </section>
      <section id="assistant">
        <h2>Let Claude Code or Cursor fetch them</h2>
        {names ? <>
          <p>Set the credentials above first, then run this in the same terminal. If you already added Toksnip, remove it with <code>claude mcp remove toksnip</code> before you start.</p>
          <Snippet text={`claude mcp add toksnip ${names.map(name => `--env ${name}="$${name}"`).join(" ")} -- uvx --from toksnip toksnip-mcp`} />
          <p>Then ask, for example:</p>
          <Snippet text={ask} />
          <p>For Cursor, add the same names under <code>env</code> in the Toksnip entry of <code>mcp.json</code>. Both tools save these values in a settings file on your computer, so use keys that can only read logs.</p>
        </> : <p>Save the output to a file in your project, then ask your assistant to read it with Toksnip. <a href="/mcp" onClick={navigate}>Set up the MCP server</a>.</p>}
      </section>
      <section id="browser-export">
        <h2>Try it without installing anything</h2>
        <p>In Grafana Explore, choose Download, then TXT. In Datadog’s Log Explorer, export as CSV. Remove secrets, then drop the file into the <a href="/compress" onClick={navigate}>compressor</a>. It takes up to 200,000 characters and sends the text to the Toksnip API.</p>
      </section>
      <section id="errors-kept">
        <h2>Are any errors dropped?</h2>
        <p>Toksnip keeps each different warning and error message at least once. Repeats that differ only in time, ID or address are grouped. After each log, the website compares the output with your text and shows how many of those messages are still there.</p>
        <p>The check finds problems by their words, such as “error”, “failed” or “timeout”, by severity, and by HTTP 5xx status. A problem written as an ordinary line can still be grouped, so keep the original log. It also covers only the lines that were fetched.</p>
      </section>
      <section id="log-privacy">
        <h2>Where do the logs go?</h2>
        <p>The terminal command and the MCP server run on your computer. Your keys go only to Loki or Datadog, and Toksnip’s servers receive neither keys nor logs. If you switch on sharing, they receive daily totals of tokens saved, and nothing from the logs. Your assistant does send the shortened log to its AI model. Toksnip does not remove secrets or personal data.</p>
        <p>We ran the Loki connection against Loki 3.5 on our own machine. The Datadog connection follows Datadog’s published API and is tested against a stand-in, not a live account. If it fails for you, <a href="/support" onClick={navigate}>tell us</a>. OpenTelemetry and all options are in the <a href={REPOSITORY_URL + "/blob/main/docs/log-integrations.md"}>full guide</a>.</p>
      </section>
    </>
  );
}

export const discovery = {
  "/connect-logs": {
    title: "Connect Loki or Datadog logs", description: "Fetch logs where they already live, and give your AI assistant a shorter version with the errors still in it.",
    body: ConnectLogs, sections: [["fetch", "Fetch in the terminal"], ["assistant", "Claude Code and Cursor"], ["browser-export", "Try without installing"], ["errors-kept", "Are errors dropped?"], ["log-privacy", "Where logs go"]],
  },
  "/claude-code-limit": {
    title: "Make your Claude Code limit last longer", description: "See what fills your limit, shorten long files before Claude reads them, and check the measured difference.",
    body: LimitGuide, sections: [["what-counts", "What uses it up"], ["shorter-files", "Read files through Toksnip"], ["measured-room", "Measured difference"], ["other-habits", "Other habits"], ["limit-caveats", "When it won’t help"]],
  },
  "/log-compressor": {
    title: "Compress logs for an LLM", description: "Trace a slow query and a payment failure through a shorter server log.",
    body: LogGuide, sections: [["compare-log", "Compare the log"], ["review-log", "Check the result"], ["private-logs", "Local processing"]],
  },
  "/mcp": {
    title: "Toksnip MCP server", description: "Set up local prompt analysis and file compression in your coding assistant.",
    body: McpGuide, sections: [["setup", "Choose an install"], ["claude-code", "Claude Code"], ["cursor", "Cursor & Claude Desktop"], ["vscode", "VS Code"], ["verify", "Verify the connection"]],
  },
  "/research": {
    title: "Prompt compression results", description: "Compare the cost of shorter prompts, repetitive logs and local file reads. Each measurement links to the original experiment.",
    body: Research, sections: [["check", "Check it yourself"], ["prompts", "Instructions"], ["logs", "Server logs"], ["mcp", "MCP file reads"], ["data", "Download data"]],
  },
};
