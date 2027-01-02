import outputCut from "./agentOutputCut.json";
import comparison from "./headroomComparison.json";
import { REPOSITORY_URL, SETUP_COMMAND } from "./brand.js";
import { GUIDE_DATES } from "./search.js";
import study from "./measurements.json";
import CopyButton from "./CopyButton.jsx";

export const number = value => value.toLocaleString("en-US");
const DOCS = "https://code.claude.com/docs/en/";
const openstack = comparison.rows.find(row => row.log === "OpenStack");

export function Snippet({ text }) {
  return <div className="info-example"><pre><code>{text}</code></pre><CopyButton text={text} /></div>;
}

export function Checked({ path, children }) {
  const date = new Date(GUIDE_DATES[path] + "T00:00:00Z")
    .toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
  return <p className="info-updated guide-checked">{`Last checked ${date}. `}{children}</p>;
}

export function Table({ label, caption, head, rows, wrap }) {
  return (
    <div className={wrap ? "study-grid study-grid--wrap" : "study-grid"} tabIndex={0} role="region" aria-label={label}>
      <table>
        <caption>{caption}</caption>
        <thead><tr>{head.map(cell => <th scope="col" key={cell}>{cell}</th>)}</tr></thead>
        <tbody>{rows.map(([first, ...cells]) =>
          <tr key={first}><th scope="row">{first}</th>{cells.map((cell, i) => <td key={i}>{cell}</td>)}</tr>
        )}</tbody>
      </table>
    </div>
  );
}

function PromptTooLong({ navigate }) {
  return (
    <>
      <section id="what-it-means">
        <h2>What does “Prompt is too long” mean?</h2>
        <p>The request does not fit in the model’s context window. It is not a usage limit, so waiting for a reset does not help. You have to send less, or use a model with a larger window.</p>
        <p>In Claude Code the request is more than your last message. It also carries the conversation so far, every file and log Claude has read, <code>CLAUDE.md</code> and tool definitions. That is why a short question can trigger the error.</p>
      </section>
      <section id="claude-code-fix">
        <h2>How do I fix it in Claude Code?</h2>
        <ol>
          <li>Run <code>/compact</code> to replace the conversation with a summary and carry on. <a href="/claude-code-compact" onClick={navigate}>What the summary keeps</a>.</li>
          <li>If that fails, or you are starting something new, run <code>/clear</code>. You can return to the old session with <code>/resume</code>.</li>
          <li>Run <code>/context</code> to see what fills the window. Large files, a long <code>CLAUDE.md</code> and MCP servers you do not use are common.</li>
          <li>If one large paste or file caused it, remove it with <code>/rewind</code> and send a shorter version. A conversation with a single exchange cannot be compacted, so <code>/compact</code> will not help there.</li>
        </ol>
        <p>Claude Code normally compacts by itself before the window is full. If you keep seeing the error, check that auto-compaction is on, and look for your exact message in <a href={DOCS + "errors#prompt-is-too-long"}>Anthropic’s error reference</a>.</p>
      </section>
      <section id="claude-chat-fix">
        <h2>How do I fix it in the Claude or ChatGPT app?</h2>
        <p>Claude’s app words it as “Your message will exceed the length limit for this chat.” Anthropic <a href="https://support.claude.com/en/articles/12466728-troubleshoot-claude-error-messages">suggests</a> splitting the content, sending only the key sections, attaching fewer files or starting a new chat. The same steps work for ChatGPT’s “message too long” error.</p>
        <p>If you start a new chat, first ask the old one for a summary of the decisions and open questions, then paste that in.</p>
      </section>
      <section id="one-big-file">
        <h2>What if a single log or document is too big?</h2>
        <p>Cut the file before you send it. What to cut depends on what it is:</p>
        <ul>
          <li><strong>A server log:</strong> group the repeated lines and keep each different error. A 2,000-line OpenStack log in our tests was {number(openstack.tokens)} tokens, more than a 200,000-token window holds. Grouped, it was {number(openstack.toksnip.tokens)}, with every warning still there. Logs with little repetition barely shrink.</li>
          <li><strong>A document with a question:</strong> keep the passages that bear on the question. Send the rest only if the answer looks incomplete.</li>
          <li><strong>Source code:</strong> name the file or function you mean. Shortening code automatically is risky.</li>
        </ul>
        <p>You can do this in the <a href="/compress" onClick={navigate}>compressor</a>, which shows what was removed. It takes up to 200,000 characters and sends the text to our API. For larger or private files, use Toksnip on your own computer:</p>
        <Snippet text={SETUP_COMMAND} />
        <p>Then ask Claude Code to “read logs/app.log with Toksnip” instead of pasting it. The counts above use GPT-4o’s tokenizer. Claude’s own count can be higher, so treat them as a guide.</p>
      </section>
      <section id="check-size">
        <h2>How do I check the size before sending?</h2>
        <p>Paste the text into the <a href="/analyze" onClick={navigate}>token counter</a>. A rough rule for English prose is four characters per token. Logs full of ids and timestamps use more tokens for the same length.</p>
        <p>Leave room for the reply and for what is already in the conversation. A file that only just fits will fail in a long session.</p>
      </section>
      <Checked path="/prompt-is-too-long">Error wording and commands change between Claude Code versions.</Checked>
    </>
  );
}

function CompactGuide({ navigate }) {
  return (
    <>
      <section id="what-compact-does">
        <h2>What does /compact do?</h2>
        <p><code>/compact</code> replaces your conversation with a summary written by Claude. The session continues with far less text behind it. You can say what matters:</p>
        <Snippet text="/compact Keep the failing test names, the files we changed and the open questions" />
        <p>To do this every time, add a “Compact instructions” heading to <code>CLAUDE.md</code> with the same kind of note.</p>
      </section>
      <section id="what-survives">
        <h2>What does Claude forget after compacting?</h2>
        <p>Anything the summary leaves out. The project’s main <code>CLAUDE.md</code>, auto memory and the current plan are loaded again from disk. The full text of files and logs is not: newer versions give Claude the paths of up to five recently changed files, so it can read them again. <code>CLAUDE.md</code> files in subfolders come back only when they are needed. Anthropic keeps <a href={DOCS + "context-window#what-survives-compaction"}>the full list</a>.</p>
        <p>Write down anything you cannot afford to lose, such as a decision or an exact error, in a file before you compact.</p>
      </section>
      <section id="compact-or-clear">
        <h2>Should I use /compact, /clear or /rewind?</h2>
        <Table label="Which command to use" caption="Three ways to shorten a session" head={["You want to", "Use", "Cost"]} rows={[
          ["Carry on with the same task", "/compact", "One summary request"],
          ["Start unrelated work", "/clear", "None"],
          ["Drop a wrong turn", "/rewind", "None"],
        ]} />
        <p>Compacting reads the whole conversation once. That is cheap while the session is active, because most of it is cached. It costs the most when you come back to a large session after a long break. If you do not need the history then, use <code>/clear</code>.</p>
        <p>The best moment is a natural break, for example after the tests pass and before the next task.</p>
      </section>
      <section id="auto-compact">
        <h2>When does Claude Code compact by itself?</h2>
        <p>On current models with a one-million-token window, the default is a 400,000-token setting, and compaction runs at about 367,000 tokens. Older models with a 200,000-token window compact near that size. You can change it:</p>
        <Snippet text="/autocompact 200k" />
        <p>A smaller number makes each later request smaller, but summarises more often. <code>/autocompact 1M</code> uses the full window, and <code>/autocompact auto</code> returns to the default. Exceptions are in <a href={DOCS + "model-config#default-auto-compact-thresholds"}>Anthropic’s documentation</a>.</p>
      </section>
      <section id="compact-less">
        <h2>How do I compact less often?</h2>
        <p>Put less into the conversation. Files and command output usually take more room than what you type.</p>
        <ul>
          <li>Ask a subagent to read long material. Its reading stays out of your session.</li>
          <li>Name the file or function, so Claude opens fewer files.</li>
          <li>Have test commands print failures only.</li>
          <li>Shorten long logs before Claude reads them. Across ten files in our test, reading through Toksnip took {number(study.mcp.total.with_tool)} tokens instead of {number(study.mcp.total.without_tool)}. The saving per file ran from about 1% to 90%.</li>
        </ul>
        <p>See <a href="/claude-code-limit" onClick={navigate}>the result for each file</a> and when Toksnip does not help.</p>
      </section>
      <Checked path="/claude-code-compact">Based on Anthropic’s Claude Code documentation. Toksnip is independent and not affiliated with Anthropic.</Checked>
    </>
  );
}

const CODEX_LOOP = "https://openai.com/index/unrolling-the-codex-agent-loop";
const codexSource = path => `https://github.com/openai/codex/blob/${outputCut.codex}/codex-rs/${path}`;

function AgentTokens({ navigate }) {
  const { rows, total } = outputCut;
  const { rows: logs } = study.logs;
  const saved = logs.map(row => row.mediumSavedPct);
  const withProblems = rows.filter(row => row.problems);
  const cutCount = rows.filter(row => row.toksnip.cut).length;
  return (
    <>
      <section id="short-answer">
        <h2>How do Claude Code and Codex use tokens?</h2>
        <p>In much the same way. The model remembers nothing between requests, so both tools send the whole conversation again each time. Three things keep that affordable: a cache for text already sent, a summary when the conversation gets long, and a limit on how much command output gets in.</p>
        <p>We have not measured which one uses fewer tokens for the same task. It depends on the model, the task and your settings.</p>
      </section>
      <section id="short-question">
        <h2>Why does a short question use so many tokens?</h2>
        <p>Because the question is the smallest part of the request. Your earlier messages, the files the model read, command output and tool descriptions all go with it. Each time the model uses a tool, another request follows with all of that again.</p>
        <p>Text that has not changed is read from a cache at a lower price. On many models a cached token costs a tenth of a new one, and on some newer ones less (<a href="https://platform.claude.com/docs/en/build-with-claude/prompt-caching">Anthropic</a>, <a href="https://developers.openai.com/api/docs/guides/prompt-caching">OpenAI</a>). Cheap is not free: at a tenth, 10,000 tokens that stay for 20 more requests cost as much as sending them twice more at full price.</p>
      </section>
      <section id="cache-breaks">
        <h2>What makes the cache stop working?</h2>
        <p>The cache matches from the start of the request. A change near the beginning means everything after it is processed again at full price, once. Common causes:</p>
        <ul>
          <li><strong>Switching models:</strong> in both tools, each model has its own cache.</li>
          <li><strong>A long break:</strong> Claude Code’s main conversation stays cached for an hour on a subscription, or five minutes with an API key. OpenAI’s API keeps text for at least 30 minutes on its recent models.</li>
          <li><strong>Changing tools:</strong> OpenAI lists this for Codex. In Claude Code, adding an MCP server usually keeps the cache, because tool details load only when needed.</li>
        </ul>
        <p>Some changes are safe. Editing a file keeps the cache in Claude Code. When you change folder or approval mode, Codex tries to add a note at the end instead of rewriting the start. Sources: <a href={DOCS + "prompt-caching"}>Claude Code’s caching page</a> and <a href={CODEX_LOOP}>OpenAI’s description of Codex</a>, from January 2026.</p>
      </section>
      <section id="long-conversations">
        <h2>What happens when the conversation gets long?</h2>
        <p>Both replace the history with a shorter version, and details can be lost. You can also do it yourself at a good moment.</p>
        <Table wrap label="Long conversations in Claude Code and Codex" caption="Default behaviour" head={["", "Claude Code", "Codex"]} rows={[
          ["Shortens by itself", "At about 367,000 tokens on current models", "By 90% of the model’s window"],
          ["Do it now", "/compact", "/compact"],
          ["Change the point", "/autocompact 200k", "model_auto_compact_token_limit"],
          ["Start fresh", "/clear", "/new"],
          ["See token use", "/usage and /context", "/status"],
        ]} />
        <p>The Codex figure comes from <a href={codexSource("protocol/src/openai_models.rs")}>its source code</a>. For Claude Code, see <a href="/claude-code-compact" onClick={navigate}>what the summary keeps</a>.</p>
      </section>
      <section id="long-output">
        <h2>Does the model see all of a long log?</h2>
        <p>Usually not. Both tools limit what one command can add:</p>
        <ul>
          <li><strong>Claude Code:</strong> up to about 30,000 characters. If a successful command prints more, Claude gets <a href={DOCS + "tools-reference#output-limits"}>a preview of up to 2,000 characters</a> and a file it can search.</li>
          <li><strong>Codex:</strong> about 10,000 tokens by default. It keeps the start and the end and <a href={codexSource("utils/string/src/truncate.rs")}>cuts the middle</a>. You can change this with <code>tool_output_token_limit</code>.</li>
        </ul>
        <p>This saves tokens, but the cut ignores what the lines say. We applied Codex’s rule to eight public logs of 2,000 lines and counted the different lines with words such as “error” or “failed”. Of {total.problems}, {total.printed.problems} were left.</p>
        <Table label="Problem lines left after Codex’s cut" caption={`Different problem lines left · ${outputCut.date} · Spark has none`}
          head={["Log", "In the log", "Printed in Codex", "Toksnip, then Codex"]}
          rows={withProblems.map(row => [row.log, row.problems, row.printed.problems, row.toksnipInCodex.problems])} />
        <p>The last column is a limit of our own tool. Toksnip kept all {total.toksnip.problems} lines, but {cutCount} of the {rows.length} shortened logs were still too long, so Codex’s cut would leave {total.toksnipInCodex.problems}. For a log this size, search for the error or time you need first.</p>
        <p>We copied the rule from Codex’s source and did not run Codex itself. Agents often search a log instead of printing it, which avoids the cut. <a href={REPOSITORY_URL + "/blob/main/backend/scripts/agent_output_cut.py"}>Run the count yourself</a>.</p>
      </section>
      <section id="what-saves">
        <h2>How much can shortening a log save?</h2>
        <p>It depends on how much the log repeats. Toksnip took the same eight logs from {number(total.tokens)} to {number(total.toksnip.tokens)} tokens, {(100 * (1 - total.toksnip.tokens / total.tokens)).toFixed(1)}% fewer. Single logs ranged from {Math.min(...saved)}% to {Math.max(...saved)}%. Typed prompts saved about 16%.</p>
        <p>Three limits apply:</p>
        <ul>
          <li>These logs were also used while building Toksnip. <a href="/research#check" onClick={navigate}>Measure your own file</a> with one command.</li>
          <li>Fewer tokens is not an equal cut in your bill. Much of a session is cached text, and replies are charged separately.</li>
          <li>We have not tested whether current Claude or GPT models answer as well from the shorter log.</li>
        </ul>
      </section>
      <section id="use-fewer">
        <h2>How do I use fewer tokens in both?</h2>
        <ol>
          <li>Start a new conversation for unrelated work.</li>
          <li>Choose the model at the start and stay with it.</li>
          <li>Ask for a search, not a whole file: “find the payment errors after 14:00 in app.log”.</li>
          <li>Make test commands print failures only.</li>
          <li>Shorten long text before it enters the conversation. Changing it later breaks the cache.</li>
          <li>Keep <code>CLAUDE.md</code> or <code>AGENTS.md</code> short, because it goes with every request.</li>
        </ol>
        <p>You may not need a tool for this. Anthropic’s guide shows <a href={DOCS + "costs#offload-processing-to-hooks-and-skills"}>a small script</a> that trims test output before Claude reads it. Toksnip is for when you do not know which words to search for: it groups repeated lines and keeps each different error. Try it on <a href="/log-compressor" onClick={navigate}>a sample log</a>, or see <a href="/grep-vs-log-compression" onClick={navigate}>how it compares with grep</a>.</p>
      </section>
      <Checked path="/claude-code-codex-tokens">Limits change between versions. Toksnip is independent and not affiliated with Anthropic or OpenAI.</Checked>
    </>
  );
}

function CompressionGuide({ navigate }) {
  const { prompts } = study;
  const score = value => (100 * value).toFixed(1) + "%";
  return (
    <>
      <section id="definition">
        <h2>What is prompt compression?</h2>
        <p>Prompt compression makes the text you send to a language model shorter while keeping what the model needs to answer. You send fewer input tokens. It does not shorten the reply, and it can remove something important.</p>
      </section>
      <section id="methods">
        <h2>Which methods are there?</h2>
        <ul>
          <li><strong>Grouping repeats:</strong> logs and test output repeat the same line with new timestamps. Keep one, count the rest. The meaning is easy to check.</li>
          <li><strong>Selecting passages:</strong> keep the sentences of a document that relate to a question. It works when the answer sits in a few places.</li>
          <li><strong>Removing words:</strong> a small model decides which words the larger one can do without. <a href="https://github.com/microsoft/LLMLingua">LLMLingua</a> from Microsoft is the best-known example. <a href="/llmlingua-vs-toksnip" onClick={navigate}>How it compares with Toksnip</a>.</li>
          <li><strong>Summarising:</strong> a model rewrites the text. It can shorten the most, and it can also change facts.</li>
        </ul>
      </section>
      <section id="does-it-hurt">
        <h2>Does it make answers worse?</h2>
        <p>It can, and the method matters more than the amount. We gave a small model {prompts.n} prompts with checkable instructions, in full and shortened:</p>
        <Table label="Instructions followed after removing words" caption={prompts.dataset + " · " + prompts.answerModel + " · " + prompts.date} head={["Method", "Tokens saved", "Instructions followed"]} rows={[
          ["Original prompt", "0%", score(prompts.baseline)],
          ...prompts.rows.map(row => [row.name, row.savedPct.toFixed(1) + "%", score(row.score)]),
        ]} />
        <p>Light removal made no clear difference. Medium removal did real harm. One small model cannot settle the question for others, so test on your own prompts. <a href="/research#prompts" onClick={navigate}>Intervals and method</a>.</p>
      </section>
      <section id="when-to-use">
        <h2>When is it worth it?</h2>
        <Table label="Where compression helps" caption="What we measured, by kind of text" head={["Text", "Saved", "Worth it?"]} rows={[
          ["Repetitive logs", "up to 94%", "Yes"],
          ["Varied logs", "from 1%", "Rarely"],
          ["Document + question", "about 46% of words", "Often"],
          ["Typed instructions", "about 16%", "Rarely"],
          ["Maths problems", "–", "No"],
        ]} />
        <p>In the document test, the shorter text still contained the answer in 92.8% of 2,000 examples. In the other 7.2% it did not. Keep the original so you can go back to it.</p>
      </section>
      <section id="caching">
        <h2>Will it lower my bill?</h2>
        <p>Not always. Providers charge much less for text they have cached, and changing earlier text breaks that cache. Shorten new material before it enters the conversation, and leave the part that repeats in every request alone. Output tokens are not affected. <a href="/prompt-caching-vs-compression" onClick={navigate}>Caching and compression compared</a>. <a href="/rtk-vs-headroom#lower-bill" onClick={navigate}>Independent tests of coding tools</a> found small savings or none.</p>
      </section>
      <section id="try-it">
        <h2>How do I try it?</h2>
        <p>Open the <a href="/compress" onClick={navigate}>prompt compressor</a>, paste a log or a document with a question, and compare the two versions. You can lock text that must stay exact. For code, use the <a href="/docs#api" onClick={navigate}>API</a> or the <a href="/mcp" onClick={navigate}>local MCP server</a>.</p>
      </section>
      <Checked path="/prompt-compression">Our figures come from the <a href="/research" onClick={navigate}>published results</a> and <a href={REPOSITORY_URL + "/blob/main/docs/evidence.md"}>evaluation notes</a>.</Checked>
    </>
  );
}

function ToolComparison({ navigate }) {
  const { rows, total, versions } = comparison;
  const missing = row => row.headroom.problem_messages_missing;
  return (
    <>
      <section id="short-answer">
        <h2>Which one should I use?</h2>
        <p>We make Toksnip, so read this with that in mind. All three can be used free, and they do different jobs.</p>
        <ul>
          <li><strong><a href="https://github.com/rtk-ai/rtk">RTK</a></strong> shortens the output of shell commands in a coding agent, such as <code>git status</code> and test runs. Choose it if command output fills your sessions and you want no extra steps.</li>
          <li><strong><a href="https://github.com/headroomlabs-ai/headroom">Headroom</a></strong> sits between your agent or app and the model, and shortens tool results, logs and JSON automatically. It keeps the originals on your computer so the model can ask for them. Choose it for agents you build or run all day.</li>
          <li><strong>Toksnip</strong> shortens a log or document when you ask, on the website or through a local MCP server. It keeps each different error line and shows what it removed. Choose it when you are investigating a log or want to check the result yourself.</li>
        </ul>
      </section>
      <section id="same-logs">
        <h2>Toksnip and Headroom on the same eight logs</h2>
        <p>The totals came out almost equal: Toksnip saved {total.toksnip.saved_pct}% and Headroom {total.headroom.saved_pct}%. They got there in different ways. Headroom cut three logs by over 95% and left most of the others nearly whole. Toksnip cut every log by some amount.</p>
        <Table label="Tokens saved on each log" caption={`Tokens saved · Toksnip ${versions.toksnip}, Headroom ${versions["headroom-ai"]} · ${comparison.tokenizer}`}
          head={["Log", "Toksnip", "Headroom", "Problem lines missing (Headroom)"]}
          rows={rows.map(row => [row.log, row.toksnip.saved_pct + "%", row.headroom.saved_pct + "%", `${missing(row)} of ${row.problem_messages}`])} />
        <p>We counted different lines containing words such as “error”, “failed” or “invalid”. Of {total.problem_messages}, the Headroom output left out {total.headroom.problem_messages_missing} and Toksnip’s left out {total.toksnip.problem_messages_missing}. Headroom does not delete them. It says how many lines it omitted and gives the model a key to fetch them, so the result depends on whether the model asks.</p>
        <p>Limits of this test: Toksnip was developed with these same public logs, which favours it. We used default settings, Toksnip at Medium and Headroom’s base install without its optional text model. No model answered questions about the logs. We did not run RTK. <a href={REPOSITORY_URL + "/blob/main/backend/scripts/compare_headroom.py"}>Run the comparison yourself</a> or read the <a href={REPOSITORY_URL + "/blob/main/frontend/src/headroomComparison.json"}>full results</a>.</p>
      </section>
      <section id="lower-bill">
        <h2>Do these tools lower the bill?</h2>
        <p>Do not count on it. Three outside tests looked at total cost, not only at the text each tool shortened:</p>
        <ul>
          <li><a href="https://blog.jetbrains.com/ai/2026/07/rtk-claude-code-token-savings/">JetBrains</a> ran Claude Code with and without RTK on 86 tasks. Median cost rose 7.6% at low effort and did not change at high effort.</li>
          <li><a href="https://quesma.com/blog/does-rtk-make-ai-coding-cheaper/">Quesma</a> ran 1,740 attempts. With RTK the total fell about 5% on one model and rose about 5% on another.</li>
          <li><a href="https://codepointer.dev/p/cutting-llm-token-costs-with-rtk">CodePointer</a> replayed 500 Claude Code sessions. Headroom saved 2.8% of spending and RTK an estimated 0.5%.</li>
        </ul>
        <p>Most of what an agent sends is conversation it has already sent, which is billed at a low cached rate. Nobody has run a test like these on Toksnip yet, and we expect the same limit to apply. Fewer tokens still help when a file does not fit or a long log crowds out your work.</p>
      </section>
      <section id="differences">
        <h2>What else differs?</h2>
        <Table wrap label="Differences between the tools" caption="From each project’s documentation" head={["", "RTK", "Headroom", "Toksnip"]} rows={[
          ["Works on", "Shell output", "All model traffic", "Files you choose"],
          ["Automatic", "Yes", "Yes", "When you ask"],
          ["In the browser", "No", "No", "Yes"],
          ["Runs locally", "Yes", "Yes", "Yes, except the website"],
          ["Licence", "Apache 2.0*", "Apache 2.0", "Apache 2.0"],
        ]} />
        <p>* RTK’s optional proxy uses the BUSL 1.1 licence. RTK can also do more than shell output through its pipelines. Headroom sends anonymous usage counts unless you turn that off. Toksnip shares counts only if you turn it on.</p>
        <p>If you mainly want to stop hitting limits, try the <a href="/claude-code-limit" onClick={navigate}>free habits</a> first.</p>
      </section>
      <Checked path="/rtk-vs-headroom">Found a mistake about one of these tools? <a href="/support" onClick={navigate}>Tell us</a> and we will correct it.</Checked>
    </>
  );
}

export const guides = {
  "/prompt-is-too-long": {
    title: "“Prompt is too long”: how to fix it", description: "Run /compact or /clear in Claude Code. In a chat app, start a new chat or send a shorter file. Here is how to choose.",
    body: PromptTooLong, sections: [["what-it-means", "What it means"], ["claude-code-fix", "Fix it in Claude Code"], ["claude-chat-fix", "Fix it in a chat app"], ["one-big-file", "One file is too big"], ["check-size", "Check the size first"]],
  },
  "/claude-code-compact": {
    title: "Claude Code /compact explained", description: "What the summary keeps, when compaction runs by itself, and when /clear is the better choice.",
    body: CompactGuide, sections: [["what-compact-does", "What it does"], ["what-survives", "What is forgotten"], ["compact-or-clear", "Compact, clear or rewind"], ["auto-compact", "Auto-compact"], ["compact-less", "Compact less often"]],
  },
  "/claude-code-codex-tokens": {
    title: "How Claude Code and Codex use tokens", description: "What each one sends, caches and cuts, and how much of a long log reaches the model.",
    body: AgentTokens, sections: [["short-answer", "The short answer"], ["short-question", "Short questions"], ["cache-breaks", "When the cache breaks"], ["long-conversations", "Long conversations"], ["long-output", "Long logs"], ["what-saves", "What shortening saves"], ["use-fewer", "Use fewer tokens"]],
  },
  "/prompt-compression": {
    title: "Prompt compression, and when it hurts", description: "How the main methods work, what we measured, and which kinds of text are worth shortening.",
    body: CompressionGuide, sections: [["definition", "What it is"], ["methods", "Methods"], ["does-it-hurt", "Effect on answers"], ["when-to-use", "When it is worth it"], ["caching", "Effect on cost"], ["try-it", "Try it"]],
  },
  "/rtk-vs-headroom": {
    title: "RTK vs Headroom vs Toksnip", description: "What each tool shortens, a test on the same logs, and what outside tests say about cost.",
    body: ToolComparison, sections: [["short-answer", "Which one to use"], ["same-logs", "Same eight logs"], ["lower-bill", "Effect on the bill"], ["differences", "Other differences"]],
  },
};
