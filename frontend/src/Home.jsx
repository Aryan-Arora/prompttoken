import { useLayoutEffect, useState } from "react";
import { CLAUDE_MCP_COMMAND, REPOSITORY_URL } from "./brand.js";
import study from "./measurements.json";
import SavingsPreview, { samples } from "./HomeSavings.jsx";
import Playground from "./Playground.jsx";
import useEntrance from "./useEntrance.js";
import Fold from "./Fold.jsx";
import CopyButton from "./CopyButton.jsx";
import EarlyAccess from "./EarlyAccess.jsx";
import "./HomeHero.css";
import "./HomeSections.css";
import "./HomeMotion.css";

const ICONS = {
  arrow: <><path d="M5 12h14M14 7l5 5-5 5" /></>,
  check: <path d="m5 12 4 4L19 6" />,
  lock: <><rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3m-4 4v3"/></>,
};
export function Icon({ name, size=20 }) { return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{ICONS[name]}</svg>; }

function Hero({ navigate, showLog }) {
  return (
    <section className="premium-hero" aria-labelledby="home-heading">
      <div className="hero-inner site-width">
        <div className="premium-hero-copy">
          <span className="home-kicker"><i /> Log and prompt compression</span>
          <h1 id="home-heading">Make your Claude Code <span>limit last longer.</span></h1>
          <p>Fit more into your Claude or ChatGPT limit. Trim logs, prompts and documents before they reach the model, protect critical instructions and review every edit.</p>
          <div className="premium-actions">
            <a className="button button-primary" href="#playground" onClick={showLog}>Try a sample log <Icon name="arrow" size={18}/></a>
            <a className="button button-secondary" href="/mcp" onClick={navigate}>
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden="true"><path d="M3 14 13 4a3 3 0 0 1 4.3 4.3L10 15.5M6 17l10-10a3 3 0 0 1 4.3 4.3L13 18.5a1 1 0 0 0 0 1.5l2 2M1 10 8 3a3 3 0 0 1 4.3 0"/></svg>
              Add to Claude / Cursor
            </a>
          </div>
          <a href="/claude-code-limit" onClick={navigate} className="hero-estimate">What uses up your limit <Icon name="arrow" size={16} /></a>
        </div>
        <Fold />
      </div>
    </section>
  );
}

const proof = [
  ["Prompts", [16.4], "Fewer tokens in written instructions",
    "On the original prompts, the model followed 49% of instructions. Light pruning retained 101% of that score (95% interval 93–112%). The test couldn’t establish a gain or rule out a loss.",
    "IFEval · 271 prompts · seed 0 · LLMLingua-2 light · Qwen2.5 1.5B", study.prompts.results],
  ["Logs", [1.2, 94.2], "Tokens saved across eight log samples",
    "Repeated Spark events shrank the most. OpenSSH barely changed. Every distinct warning and error message survived in these tests.",
    "LogHub · 2,000 lines per sample · Medium", study.logs.results],
  ["RAG context", [46.2], "Fewer words in retrieved passages",
    "The reference answer was still in the text for 92.8% of questions. This checks whether the words survived. It doesn’t measure the model’s answer quality.",
    "SQuAD · 2,000 questions · seed 0 · Aggressive", REPOSITORY_URL + "/blob/main/backend/results/selection_ceiling_squad_n2000.json"],
];

function BenchmarkResult({ entry }) {
  const [label, values, title, detail, source, results] = entry;
  const [ref, phase] = useEntrance();
  const low = values.length === 2 ? values[0] : 0;
  const high = values.at(-1);
  return (
    <article ref={ref} className="proof-story-result" data-motion={phase}>
      <span>{label}</span>
      <strong>{values.join("–")}%</strong>
      <h3>{title}</h3>
      <div className="proof-scale" aria-hidden="true">
        <div className="proof-rail">
          <div className="proof-extent" style={{ left: low + "%", width: high - low + "%" }}>
            <div className="proof-fill" />
          </div>
        </div>
        <div className="proof-ticks"><span>0%</span><span>50%</span><span>100%</span></div>
      </div>
      <p className="proof-story-detail">{detail}</p>
      <small>{source} · <a href={results}>Results file</a></small>
    </article>
  );
}

function Evidence({ navigate }) {
  return (
    <section className="proof-story site-width" aria-labelledby="proof-title">
      <div className="proof-heading">
        <span className="home-kicker">Benchmark results</span>
        <h2 id="proof-title">How much can you cut?</h2>
        <p>Check the trade-off on a task like yours. Compare each method with the original input, then decide how much to trim.</p>
        <div className="proof-actions">
          <a className="button button-secondary" href="/benchmarks" onClick={navigate}>Compare methods <Icon name="arrow" size={16} /></a>
          <a className="home-text-link" href="/research" onClick={navigate}>Read the study</a>
        </div>
      </div>
      <div>
        {proof.map(entry => <BenchmarkResult key={entry[0]} entry={entry} />)}
      </div>
    </section>
  );
}

const modes = {
  web: {
    name: "Web app", title: "Polish a prompt before you send it.",
    description: "Paste your instructions, protect the lines that must stay exact and review every edit. Copy the shorter prompt into your chat.",
    snippet: samples.find(sample => sample.id === "prompt").text,
    action: "Try this prompt", href: "/compress?example=prompt",
  },
  api: {
    name: "REST API", title: "Trim every request.",
    description: "Run Toksnip before your model call. Check the warnings, pass the compressed text to your model and track token savings in your dashboard.",
    snippet: `curl https://toksnip.vercel.app/api/v1/compress \\
  -H "Authorization: Bearer $TOKSNIP_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"text":"Please summarize this report in order to explain the outage.","method":"auto"}'`,
    action: "Get API key", href: "/account",
  },
  mcp: {
    name: "MCP", title: "Skip the copy and paste.",
    description: "Ask Claude Code or Cursor to read a log through Toksnip. The local server compacts the file before the assistant gets the result.",
    snippet: CLAUDE_MCP_COMMAND,
    action: "Set up Claude or Cursor", href: "/mcp",
  },
};

function Snippet({ mode }) {
  return (
    <div className="integration-code">
      <div><span/><span/><span/><strong>{{ web: "prompt.txt", api: "curl", mcp: "Claude Code · uv required" }[mode]}</strong></div>
      <pre><code>{modes[mode].snippet}</code></pre>
      <CopyButton text={modes[mode].snippet} />
    </div>
  );
}

function Integrations({ navigate, accounts }) {
  const [mode, setMode] = useState("web");
  const current = modes[mode];
  const showSetup = !accounts && mode === "api";
  return (
    <section className="integration-section site-width" aria-labelledby="integration-title">
      <div className="integration-heading">
        <span className="home-kicker">Web · REST · MCP</span>
        <h2 id="integration-title">Where do you work?</h2>
      </div>
      <div className="integration-stage">
        <div className="integration-tabs" role="group" aria-label="Choose integration">
          {Object.entries(modes).map(([id, item]) => (
            <button key={id} aria-pressed={mode === id} onClick={() => setMode(id)}>{item.name}</button>
          ))}
        </div>
        <div className="integration-copy">
          <h3>{current.title}</h3>
          <p>{current.description}</p>
          <a href={showSetup ? "/start#start-api" : current.href} onClick={navigate}>
            {showSetup ? "API setup" : current.action} <Icon name="arrow" size={16} />
          </a>
        </div>
        <Snippet key={mode} mode={mode} />
      </div>
    </section>
  );
}

const plans = [
  ["Free", "2M", "No card required", ["Web compressor and analyzer", "Personal API key", "Local MCP server"]],
  ["Pro", "50M", "For production", ["Everything in Free", "25× the Free allowance", "One account for your apps"]],
  ["Team", "250M", "Shared across 5 seats", ["Everything in Pro", "Individual API keys", "Invite people with a link"]],
];

function Pricing({ navigate, accounts, signedIn }) {
  const [plan, setPlan] = useState("Pro");

  function askFor(event, name) {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    setPlan(name);
    requestAnimationFrame(() => document.getElementById("early-access-email")?.focus({ preventScroll: true }));
  }

  return (
    <section className="pricing-section site-width" id="pricing" aria-labelledby="pricing-title">
      <div className="pricing-heading">
        <span className="home-kicker">Plans</span>
        <h2 id="pricing-title">Your first 2 million API tokens are free every month.</h2>
        <p>Use the web app without an account. Create a key when you’re ready to connect your code.</p>
      </div>
      <div className="pricing-plans">
        {plans.map(([name, amount, audience, features], i) => (
          <article key={name} className={i === 1 ? "is-featured" : ""}>
            <span>{audience}</span><h3>{name}</h3>
            <strong>{amount}</strong><small>API input tokens / month</small>
            <ul>{features.map(feature => <li key={feature}><Icon name="check" size={15}/>{feature}</li>)}</ul>
            {i === 0
              ? <a className="button button-secondary" href={accounts ? "/account" : "/compress?example=logs"} onClick={navigate}>{signedIn ? "Dashboard" : "Start free"}</a>
              : <a className={`button ${i === 1 ? "button-primary" : "button-secondary"}`} href="#early-access" onClick={(event) => askFor(event, name)}>Get early access</a>}
          </article>
        ))}
      </div>
      <EarlyAccess plan={plan} setPlan={setPlan} />
    </section>
  );
}

export default function Home({ navigate, accounts, signedIn, openDraft }) {
  const [draft, setDraft] = useState({ text: "", result: null });
  const [sampleId, setSampleId] = useState("logs");

  function showLog(event) {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    setSampleId("logs");
  }

  function tryText(event) {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    setSampleId("draft");
    requestAnimationFrame(() => document.getElementById("play-input")?.focus({ preventScroll: true }));
  }

  useLayoutEffect(() => {
    // The browser may resolve the fragment before React mounts these sections.
    const section = window.location.hash.slice(1);
    if (["playground", "savings", "pricing", "early-access"].includes(section)) {
      document.getElementById(section)?.scrollIntoView({ block: "start" });
    }
  }, []);

  return (
    <div className="premium-home">
      <Hero navigate={navigate} showLog={showLog} />
      <Playground sampleId={sampleId} select={setSampleId} draft={draft} setDraft={setDraft}
        navigate={navigate} openDraft={openDraft} />
      <div className="home-sticky-cta">
        <div className="site-width">
          <span><strong>Toksnip</strong> / Log and prompt compression</span>
          <div>
            <a href="#playground" onClick={tryText}>Try it free</a>
            <a href="#savings">Savings</a>
            <a href="#pricing">Plans</a>
            <a href="/mcp" onClick={navigate}>Add MCP</a>
          </div>
        </div>
      </div>
      <SavingsPreview navigate={navigate} result={draft.result} sampleId={sampleId} onSampleChange={setSampleId} />
      <Evidence navigate={navigate} />
      <section className="control-section site-width">
        <div className="control-copy">
          <span className="home-kicker">Protected text</span>
          <h2>Keep critical text exactly as written.</h2>
          <p>Highlight an order ID, a quote or a system rule in the full editor. Choose Protect selection to keep those characters byte for byte, then check the changes around them.</p>
          <a className="button button-primary" href="/compress" onClick={navigate}>Protect a selection</a>
        </div>
        <div className="control-diff">
          <div><span>Original</span><p><del>Please carefully </del>review <mark>order 88421</mark> <del>in order </del>to explain the timeout.</p></div>
          <div><span>Compressed</span><p>review <mark>order 88421</mark> to explain the timeout.</p></div>
          <small><Icon name="lock" size={14}/>Protected text copied exactly</small>
        </div>
      </section>
      <Integrations navigate={navigate} accounts={accounts} />
      <Pricing navigate={navigate} accounts={accounts} signedIn={signedIn} />
      <section className="final-cta">
        <div className="site-width">
          <span className="home-kicker">Ready to try your own input?</span>
          <h2>How short can your next log be?</h2>
          <div className="premium-actions">
            <a className="button button-primary" href="#playground" onClick={tryText}>Compress my text <Icon name="arrow" size={17} /></a>
            {accounts && <a className="button button-secondary" href="/account" onClick={navigate}>Get API key</a>}
            <a className="button button-secondary" href="/mcp" onClick={navigate}>Add to Claude / Cursor</a>
          </div>
        </div>
      </section>
    </div>
  );
}
