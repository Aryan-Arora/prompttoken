import lingua from "./llmlinguaComparison.json";
import cuts from "./logCuts.json";
import { REPOSITORY_URL, SETUP_COMMAND } from "./brand.js";
import study from "./measurements.json";
import { Checked, Snippet, Table, number } from "./Guides.jsx";

const saved = (before, after) => (100 * (1 - after / before)).toFixed(0) + "%";
const source = path => `${REPOSITORY_URL}/blob/main/${path}`;

function HowItHelps({ navigate }) {
  const openstack = cuts.rows.find(row => row.log === "OpenStack");
  const logSavings = study.logs.rows.map(row => row.mediumSavedPct);
  return (
    <>
      <section id="in-short">
        <h2>What does Toksnip do for you?</h2>
        <p>It makes long text shorter before an AI model reads it, and shows you what was left out. The text then fits where it did not fit before, and uses less of your limit. It helps most with long logs and long documents.</p>
        <Table wrap label="Who Toksnip helps and how" caption="Find your situation" head={["You have", "You do", "You get"]} rows={[
          ["A long log and a bug", "Drop the log into the website, or ask Claude Code to read it with Toksnip", "Repeated lines grouped, each different warning and error kept"],
          ["A usage limit that runs out", "Let Claude Code, Codex or Cursor read long files through Toksnip", "More room for the rest of your session"],
          ["A long document and one question", "Paste the document and type the question", "The passages that bear on the question"],
          ["An app that sends logs or documents to a model", "Call the API before the model", "Fewer input tokens on each new text"],
        ]} />
      </section>
      <section id="debugging">
        <h2>You are debugging from a long log</h2>
        <p><strong>The problem:</strong> the log does not fit, or it fills the conversation with thousands of near-identical lines. You could send only the errors, but the cause is often an ordinary line further up.</p>
        <p><strong>What you get:</strong> one copy of each repeated line with a count, every different warning and error, the lines around them, and values that stand out, such as one slow request among fast ones. A 2,000-line OpenStack log went from {number(openstack.tokens)} tokens to {number(openstack.toksnip.tokens)}.</p>
        <p>How much it saves depends on the log: from {Math.min(...logSavings)}% to {Math.max(...logSavings)}% in our eight test logs. <a href="/log-compressor" onClick={navigate}>See it on a sample log</a>, or <a href="/grep-vs-log-compression" onClick={navigate}>compare it with grep and tail</a>.</p>
      </section>
      <section id="limits">
        <h2>Your Claude Code or Codex limit runs out</h2>
        <p><strong>The problem:</strong> a log that Claude reads early is sent again with each later request. It keeps using your limit long after you have finished with it.</p>
        <p><strong>What you do:</strong> connect Toksnip once, then ask for long files to be read with it.</p>
        <Snippet text={SETUP_COMMAND} />
        <p><strong>What you get:</strong> across ten files in our test, {number(study.mcp.total.without_tool)} tokens became {number(study.mcp.total.with_tool)}. Your whole limit stretches by less than that, because it also counts the conversation and the replies. <a href="/claude-code-limit" onClick={navigate}>See each file</a>.</p>
        <p>In Codex, a shortened log that is still very long <a href="/claude-code-codex-tokens#long-output" onClick={navigate}>loses its middle</a>. Search a log that size first.</p>
      </section>
      <section id="documents">
        <h2>You have a question about a long document</h2>
        <p><strong>The problem:</strong> you need one answer from a contract, a handbook or a report, and most of it has nothing to do with your question.</p>
        <p><strong>What you get:</strong> the sentences that relate to the question, in their original words. At the strongest setting, about 46% of the words were removed in a test of 2,000 short passages, and the answer was still there in 92.8% of them. In the rest it was gone, so keep the original and lock any text that must stay.</p>
        <p><a href="/compress" onClick={navigate}>Try it with your document</a>. No account is needed.</p>
      </section>
      <section id="building">
        <h2>You are building an app or an agent</h2>
        <p><strong>The problem:</strong> your code sends tool output, logs or retrieved text to a model many times a day, and each new piece is charged at the full input price.</p>
        <p><strong>What you do:</strong> shorten each piece once, before it enters the conversation. Use the <a href="/docs#api" onClick={navigate}>API</a>, or the <a href="/mcp" onClick={navigate}>local server</a> if the text must stay on your machine. Logs can come straight from <a href="/connect-logs" onClick={navigate}>Loki or Datadog</a>.</p>
        <p>Leave the instructions that repeat in every request alone. <a href="/prompt-caching-vs-compression" onClick={navigate}>Caching does more there</a>.</p>
      </section>
      <section id="not-for-you">
        <h2>When is Toksnip the wrong choice?</h2>
        <ul>
          <li><strong>Short chat messages.</strong> Typed prompts save about 16%, which is a few words.</li>
          <li><strong>Source code.</strong> Name the file or function instead.</li>
          <li><strong>Maths problems and exact wording.</strong> Every word can matter.</li>
          <li><strong>Logs where every line is different.</strong> There is nothing to group.</li>
          <li><strong>You already know the error you want.</strong> Use <code>grep</code>.</li>
          <li><strong>You want all agent traffic shortened automatically.</strong> <a href="/rtk-vs-headroom" onClick={navigate}>RTK or Headroom</a> fit better.</li>
        </ul>
        <p>We have not tested whether current Claude or GPT models answer as well from the shorter text. One small model did on logs, in a test with planted problems. If an answer matters, check it against the original.</p>
      </section>
      <section id="start-here">
        <h2>How do I check it on my own file?</h2>
        <p>Paste it into <a href="/compress" onClick={navigate}>the website</a> and read the before and after. To keep the file on your computer, run this. It needs <a href="https://docs.astral.sh/uv/getting-started/installation/">uv</a>.</p>
        <Snippet text="uvx toksnip@latest try app.log" />
      </section>
      <Checked path="/how-toksnip-helps">Figures come from our <a href="/research" onClick={navigate}>published results</a> and <a href={source("docs/evidence.md")}>evaluation notes</a>.</Checked>
    </>
  );
}

const PLACES = [
  ["detail", "In the error line itself"],
  ["nearby", "3 or 4 lines before the error"],
  ["distant", "About 40 to 55 lines before"],
  ["outlier", "One slow request among fast ones"],
];

function GrepComparison({ navigate }) {
  const { rows, total, planted } = cuts;
  const spark = rows.find(row => row.log === "Spark");
  const kept = (tool, kind) => `${planted.kept[tool][kind]} of ${planted.perKind}`;
  return (
    <>
      <section id="short-answer">
        <h2>Which one should I use?</h2>
        <p>Start with <code>grep</code> if you know what you are looking for. It is free, already installed, and it cut our test logs more than Toksnip did. We make Toksnip, so we are telling you this first.</p>
        <Table wrap label="Which way to shorten a log" caption="Ways to shorten a log" head={["", "Use it when", "What it misses"]} rows={[
          ["tail", "The program has just crashed", "Anything earlier"],
          ["grep", "You know the error, id or time", "Causes that do not contain your words"],
          ["Toksnip", "You do not know what went wrong", "Routine values, and it cuts less"],
        ]} />
      </section>
      <section id="commands">
        <h2>The commands</h2>
        <p>The last 200 lines:</p>
        <Snippet text="tail -n 200 app.log > short.txt" />
        <p>Problem lines, with three lines around each:</p>
        <Snippet text={'grep -iE -C 3 "error|fail|fatal|warn|exception|denied|refused|timeout" app.log > short.txt'} />
        <p>Repeats grouped, and everything different kept. This runs on your computer and needs <a href="https://docs.astral.sh/uv/getting-started/installation/">uv</a>:</p>
        <Snippet text="uvx --from toksnip toksnip-logs file app.log > short.txt" />
      </section>
      <section id="same-logs">
        <h2>How much does each one cut?</h2>
        <p>We ran all three on eight public logs of 2,000 lines:</p>
        <Table label="Tokens left in each log" caption={`Tokens left · ${cuts.tokenizer} · Toksnip ${cuts.toksnip}, Medium`}
          head={["Log", "Full", "tail", "grep", "Toksnip"]}
          rows={[...rows.map(row => [row.log, number(row.tokens), number(row.tail.tokens), number(row.grepContext.tokens), number(row.toksnip.tokens)]),
            ["Total", number(total.tokens), number(total.tail.tokens), number(total.grepContext.tokens), number(total.toksnip.tokens)]]} />
        <p><code>tail</code> removed {saved(total.tokens, total.tail.tokens)}, <code>grep</code> with context {saved(total.tokens, total.grepContext.tokens)} and Toksnip {saved(total.tokens, total.toksnip.tokens)}. Of {total.problems} different problem lines, <code>tail</code> kept {total.tail.problems}. The other two kept all of them. For <code>grep</code> that is no surprise, because it searched for the same words we counted.</p>
        <p>Three logs show its limits. Spark has no line with those words, so <code>grep</code> returned {number(spark.grepContext.tokens)} tokens: an empty file. In Zookeeper and OpenSSH, problem lines are everywhere, so it returned the whole file. Toksnip did little better on those two.</p>
      </section>
      <section id="the-cause">
        <h2>Is the cause still in there?</h2>
        <p>An error line often says what broke, not why. We planted {number(planted.perKind * PLACES.length)} problems in 100-line pieces of the same logs, then checked whether the line with the answer was still there:</p>
        <Table label="Where the answer was and how often it survived" caption="Answer still in the shorter log"
          head={["Where the answer was", "tail", "grep", "Toksnip"]}
          rows={PLACES.map(([kind, label]) => [label, kept("tail", kind), kept("grepContext", kind), kept("toksnip", kind)])} />
        <p><code>grep</code> was much shorter here too: it removed {saved(planted.tokens.full, planted.tokens.grepContext)} of the tokens, against {saved(planted.tokens.full, planted.tokens.toksnip)} for Toksnip. <code>tail</code> was given the same space as Toksnip. That is the trade: <code>grep</code> for size, grouping for the lines you did not think to search for.</p>
        <p>Limits of this test: we wrote these problems while building Toksnip, and its rules were adjusted to keep such lines, so the perfect score favours it. Real incidents are messier. No model was asked anything. <a href={source("backend/scripts/compare_log_cuts.py")}>Run it yourself</a> or read <a href={source("frontend/src/logCuts.json")}>all the numbers</a>.</p>
      </section>
      <section id="outside-test">
        <h2>What does independent research say?</h2>
        <p><a href="https://arxiv.org/abs/2605.28876">LogDx-CI</a>, a 2026 study, asked three models to diagnose 35 failed GitHub Actions runs. Out of 1, the full log scored 0.353, the last 200 lines 0.614 and <code>grep</code> with context 0.639. The best method, 0.670, used <code>grep</code> and switched to another tool when its result was too long.</p>
        <p>When the model could search the log by itself, the gap between the best and worst method shrank from 0.42 to 0.06. So with Claude Code or Codex, asking it to search the file is a good first step. Toksnip was not in the study.</p>
      </section>
      <section id="together">
        <h2>Can I use them together?</h2>
        <p>Yes. Narrow the log by time first, then group what is left. Do not filter by error before grouping, because that removes the ordinary lines that may hold the cause.</p>
        <Snippet text={'kubectl logs deploy/api --since=1h | uvx --from toksnip toksnip-logs file - > short.txt'} />
        <p>In Claude Code or Cursor, the <a href="/mcp" onClick={navigate}>local server</a> does the same when you ask it to read a log with Toksnip. To see the result first, open <a href="/log-compressor" onClick={navigate}>the sample log</a>.</p>
      </section>
      <Checked path="/grep-vs-log-compression">Remove passwords and personal data before you send a log to any AI model. None of these commands does it for you.</Checked>
    </>
  );
}

// Anthropic's standard prices relative to one new input token: write for five minutes, then read.
const WRITE = 1.25, READ = 0.1, LOG = 10_000, LATER = 20;

function CachingComparison({ navigate }) {
  const { tokens, toksnip } = cuts.total;
  const short = Math.round(LOG * toksnip.tokens / tokens);
  const cached = (size, reads) => size * (WRITE + READ * reads);
  const rows = [
    ["Full log, no cache", LOG * (LATER + 1)],
    ["Full log, cached", cached(LOG, LATER)],
    ["Shortened first, then cached", cached(short, LATER)],
    ["Cached, then shortened halfway", cached(LOG, LATER / 2 - 1) + cached(short, LATER / 2)],
  ].map(([name, cost]) => [name, number(Math.round(cost))]);
  return (
    <>
      <section id="short-answer">
        <h2>Should I use caching or compression?</h2>
        <p>Use caching for text that repeats in every request, and compression for long text that is new. They work together if you shorten text before it enters the conversation. Shortening it later can cost more than leaving it alone.</p>
        <Table wrap label="Prompt caching and prompt compression compared" caption="What each one does" head={["", "Caching", "Compression"]} rows={[
          ["What changes", "The price of repeated text", "The text itself"],
          ["Best for", "Instructions, tools, earlier messages", "New logs, documents and tool output"],
          ["Fits more in the window", "No", "Yes"],
          ["Can change the answer", "No", "Yes, if it removes something needed"],
          ["First request", "Same price or a little more", "Cheaper"],
          ["Shorter replies", "No", "No"],
        ]} />
      </section>
      <section id="how-caching-works">
        <h2>How does prompt caching work?</h2>
        <p>The provider stores the start of your request. If the next request starts with exactly the same text, that part is charged at a lower rate. One change near the start means that everything after it is processed again.</p>
        <ul>
          <li><strong>Claude:</strong> storing text for five minutes costs 1.25 times the input price, and reading it back costs a tenth, or less on some newer models. The text must be at least 512 to 4,096 tokens long, depending on the model (<a href="https://platform.claude.com/docs/en/build-with-claude/prompt-caching">Anthropic</a>).</li>
          <li><strong>OpenAI:</strong> caching is on by default, from 1,024 tokens on recent models. Those also charge 1.25 times for storing and a tenth or less for reading (<a href="https://developers.openai.com/api/docs/guides/prompt-caching">OpenAI</a>).</li>
        </ul>
        <p>Claude Code and Codex do this for you. <a href="/claude-code-codex-tokens#cache-breaks" onClick={navigate}>What breaks their cache</a>.</p>
      </section>
      <section id="worked-example">
        <h2>What does each one cost?</h2>
        <p>Take a {number(LOG)}-token log that stays in the conversation for {LATER} more requests. The numbers below are in full-price tokens, so you can multiply them by your model’s input price:</p>
        <Table label="Cost of one log over a conversation" caption="Input cost of the log only" head={["Method", "Full-price tokens"]} rows={rows} />
        <p>Caching saves far more here than compression does, because the log is sent so many times. Shortening first saves a further third. Shortening halfway is the dearest of the three cached options: you pay to store the log twice. In practice it is worse, because everything after the log is stored again too.</p>
        <p>This is arithmetic, not a measured bill. It uses Anthropic’s standard rates and the {saved(tokens, toksnip.tokens)} that Toksnip saved over eight public logs. Your log may save much less or more. If you ask about a log only once, caching does nothing for it and compression does all the work.</p>
      </section>
      <section id="what-tests-say">
        <h2>What have others measured?</h2>
        <ul>
          <li><a href="https://arxiv.org/abs/2601.06007">A study by PwC researchers</a> found that caching cut the API cost of long agent sessions by 41% to 80%, across models from three providers.</li>
          <li><a href="https://arxiv.org/abs/2607.15516">A paper from PayPal</a> shows how compression can backfire. In a customer-service test, shortening the prompt differently for each question cost 40.1% more than doing nothing, because it kept breaking the cache. Shortening once, the same way for every question, was cheaper. It tested one model, Claude Sonnet 4.6.</li>
        </ul>
        <p>Neither study tested Toksnip.</p>
      </section>
      <section id="use-both">
        <h2>How do I use both?</h2>
        <ol>
          <li>Put the parts that never change first: tools, instructions, examples. Leave them as they are.</li>
          <li>Shorten each new log or document once, before you add it.</li>
          <li>Put the shortened text and the question after the fixed part.</li>
          <li>Do not go back and edit earlier messages to save tokens.</li>
          <li>Check the cached token counts in the API reply. If they are zero, something at the start is changing.</li>
        </ol>
        <p>Choosing passages for a question is fine for a document you use once. If you will ask many questions about the same document, send it whole and let the cache work.</p>
      </section>
      <section id="where-toksnip-fits">
        <h2>Where does Toksnip fit?</h2>
        <p>At step 2. It groups repeated log lines and picks out the passages of a document that match a question, and it shows what was removed. It does not manage your cache. Use it on <a href="/compress" onClick={navigate}>the website</a>, through the <a href="/docs#api" onClick={navigate}>API</a>, or in <a href="/mcp" onClick={navigate}>Claude Code and Cursor</a>. If your text is short or mostly repeats, you need caching and not us.</p>
      </section>
      <Checked path="/prompt-caching-vs-compression">Cache prices differ between models and change often. Check your provider’s page before you plan around them.</Checked>
    </>
  );
}

function LinguaComparison({ navigate }) {
  const light = study.prompts.rows[0];
  const { rows, total, planted } = lingua;
  const grew = rows.filter(row => row.llmlingua.tokens > row.tokens).map(row => row.log);
  const kept = (tool, kind) => `${planted.kept[tool][kind]} of ${planted.perKind}`;
  const score = value => (100 * value).toFixed(1) + "%";
  return (
    <>
      <section id="short-answer">
        <h2>Which one should I use?</h2>
        <p>They are not pure rivals. <a href="https://github.com/microsoft/LLMLingua">LLMLingua</a> is a Python library from Microsoft that removes words a model can probably do without. Toksnip is a finished tool that picks a method by the kind of text, and for typed prompts the method it uses on its website is LLMLingua-2. We make Toksnip, so read this with that in mind.</p>
        <ul>
          <li><strong>Choose LLMLingua</strong> if you write Python, want to set the compression rate yourself, work mostly with prose, and can run a model.</li>
          <li><strong>Choose Toksnip</strong> if you have logs, want to see what was removed, or want it to work in a browser, Claude Code or Cursor without writing code.</li>
        </ul>
      </section>
      <section id="how-they-work">
        <h2>How do they shorten text?</h2>
        <p>LLMLingua-2 reads the text with a small model and gives each word a score. It drops the lowest ones until it reaches the rate you set. It was <a href="https://arxiv.org/abs/2403.12968">trained on meeting transcripts</a>, and its authors name that as a limitation, though it also did well on other kinds of prose.</p>
        <p>Toksnip looks at the text first:</p>
        <ul>
          <li><strong>Logs:</strong> whole lines are kept or grouped. Nothing is cut inside a line, and no model is used.</li>
          <li><strong>A document with a question:</strong> whole sentences are kept or dropped.</li>
          <li><strong>Typed prompts:</strong> LLMLingua-2 at a light setting, with sentences that look like rules locked. This runs on the website. The version on your computer uses simpler rules unless you install the model.</li>
        </ul>
      </section>
      <section id="results">
        <h2>What do the results say?</h2>
        <p>LLMLingua’s authors report prompts two to five times shorter with little loss on their tasks. An earlier version is described as reaching 20 times. Those tests used long prose, examples and retrieved documents.</p>
        <p>We tested LLMLingua-2 on {study.prompts.n} short instructions instead, with one small model answering. At a light setting it saved {light.savedPct.toFixed(1)}% and the model followed {score(light.score)} of the instructions, against {score(study.prompts.baseline)} with the full prompt. That is no clear difference. Short instructions have little to remove, so do not expect large cuts there. <a href="/research#prompts" onClick={navigate}>Method and intervals</a>.</p>
      </section>
      <section id="same-logs">
        <h2>Which one is better on logs?</h2>
        <p>Toksnip, in our test. We set LLMLingua-2 to keep the same share of each log that Toksnip kept:</p>
        <Table label="Tokens left in each log" caption={`Tokens left · ${lingua.tokenizer} · LLMLingua ${lingua.versions.llmlingua}, Toksnip ${lingua.versions.toksnip}`}
          head={["Log", "Full", "LLMLingua-2", "Toksnip"]}
          rows={[...rows, { log: "Total", ...total }].map(row => [row.log, number(row.tokens), number(row.llmlingua.tokens), number(row.toksnip.tokens)])} />
        <p>LLMLingua-2 puts spaces around punctuation, and logs are full of it. Counted for a GPT model, {grew.length} logs came out longer than the original: {grew.join(", ")}. It also removes words inside lines. Of {total.problems} different problem lines, {total.llmlingua.problems} came through complete, against {total.toksnip.problems} with Toksnip. A line with a missing word can still be readable, so we also planted {planted.perKind * PLACES.length} problems and looked for the answer:</p>
        <Table label="Where the answer was and how often it survived" caption="Answer still readable in the shorter log"
          head={["Where the answer was", "LLMLingua-2", "Toksnip"]}
          rows={PLACES.map(([kind, label]) => [label, kept("llmlingua", kind), kept("toksnip", kind)])} />
        <p>LLMLingua-2 kept most of the answers, and its weak spot was the error line itself, where hosts and ports lost a piece.</p>
        <p>Limits: this is not what LLMLingua was made for. We used its smaller model with the settings from its README, and its larger model may do better. Toksnip was developed on these same logs, and the planted problems were written for it. No AI model answered questions here. <a href={source("backend/scripts/compare_llmlingua.py")}>Run it yourself</a> or read <a href={source("frontend/src/llmlinguaComparison.json")}>all the numbers</a>.</p>
      </section>
      <section id="differences">
        <h2>What else differs?</h2>
        <Table wrap label="LLMLingua and Toksnip compared" caption="From each project’s code and documentation" head={["", "LLMLingua", "Toksnip"]} rows={[
          ["What it is", "Python library", "Website, API, local MCP server, command line"],
          ["Needs a model", "Yes", "Not for logs or basic cleanup"],
          ["You choose", "The rate or a token target", "Light, Medium or Aggressive"],
          ["Keep exact text", "Forced words and marked sections", "Select any text to lock it"],
          ["Shows what was cut", "Returns word labels if asked", "Before and after view"],
          ["Latest package", "0.2.2, April 2024", cuts.toksnip + ", December 2026"],
          ["Licence", "MIT", "Apache 2.0"],
        ]} />
        <p>LLMLingua also plugs into LangChain and LlamaIndex. If your pipeline already uses one of those, it is the shorter route.</p>
      </section>
      <section id="neither">
        <h2>When should I use neither?</h2>
        <p>Leave source code, maths and contract wording as they are. Removing single words there can change the meaning. If the same long prompt goes out with every request, <a href="/prompt-caching-vs-compression" onClick={navigate}>caching</a> is likely to save more. For a log where you already know the error, <a href="/grep-vs-log-compression" onClick={navigate}>use grep</a>.</p>
      </section>
      <section id="try-both">
        <h2>How do I try both?</h2>
        <p>LLMLingua downloads a model the first time:</p>
        <Snippet text={`pip install llmlingua

from llmlingua import PromptCompressor
compressor = PromptCompressor(
    "microsoft/llmlingua-2-bert-base-multilingual-cased-meetingbank",
    use_llmlingua2=True, device_map="cpu")
print(compressor.compress_prompt(text, rate=0.66)["compressed_prompt"])`} />
        <p>Toksnip needs no setup in <a href="/compress" onClick={navigate}>the browser</a>. Use the same text in both, then ask your model the same question with each version. That tells you more than the token count.</p>
      </section>
      <Checked path="/llmlingua-vs-toksnip">Toksnip is independent and not affiliated with Microsoft. Found a mistake? <a href="/support" onClick={navigate}>Tell us</a>.</Checked>
    </>
  );
}

export const comparisons = {
  "/llmlingua-vs-toksnip": {
    title: "LLMLingua vs Toksnip", description: "One is a library that removes words, the other a tool that picks a method for each kind of text. Which suits what you send.",
    body: LinguaComparison, sections: [["short-answer", "Which one to use"], ["how-they-work", "How they work"], ["results", "Results on prompts"], ["same-logs", "Results on logs"], ["differences", "Other differences"], ["neither", "When to use neither"], ["try-both", "Try both"]],
  },
  "/how-toksnip-helps": {
    title: "What Toksnip helps you do", description: "Four situations where shorter text helps, what you do and what you get. And when you should use something else.",
    body: HowItHelps, sections: [["in-short", "In short"], ["debugging", "Debugging from a log"], ["limits", "Usage limits"], ["documents", "Long documents"], ["building", "Apps and agents"], ["not-for-you", "When not to use it"], ["start-here", "Check your own file"]],
  },
  "/grep-vs-log-compression": {
    title: "grep, tail or a log compressor?", description: "Three ways to shorten a log for Claude or ChatGPT, tested on the same eight logs.",
    body: GrepComparison, sections: [["short-answer", "Which one to use"], ["commands", "The commands"], ["same-logs", "How much each cuts"], ["the-cause", "Is the cause kept?"], ["outside-test", "Independent research"], ["together", "Use them together"]],
  },
  "/prompt-caching-vs-compression": {
    title: "Prompt caching vs prompt compression", description: "One makes repeated text cheaper, the other makes new text shorter. When to use each, with a worked example.",
    body: CachingComparison, sections: [["short-answer", "Which one to use"], ["how-caching-works", "How caching works"], ["worked-example", "A worked example"], ["what-tests-say", "What others measured"], ["use-both", "Use both"], ["where-toksnip-fits", "Where Toksnip fits"]],
  },
};
