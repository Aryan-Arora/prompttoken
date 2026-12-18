import { useLayoutEffect, useRef, useState } from "react";
import { CLAUDE_MCP_COMMAND, REPOSITORY_URL } from "./brand.js";
import SavingsPreview, { samples } from "./HomeSavings.jsx";
import CopyButton from "./CopyButton.jsx";
import "./HomeHero.css";
import "./HomeSections.css";
import "./HomeMotion.css";

const ICONS = {
  arrow: <><path d="M5 12h14M14 7l5 5-5 5" /></>,
  check: <path d="m5 12 4 4L19 6" />,
  lock: <><rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3m-4 4v3"/></>,
};
export function Icon({ name, size=20 }) { return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{ICONS[name]}</svg>; }
const clamp=(n)=>Math.min(1,Math.max(0,n));

const logRows = [
  ["info", "10:00:01", "GET /v1/orders", "200 in 39ms"],
  ["repeat", "10:00:02", "GET /v1/orders", "200 in 40ms"],
  ["repeat", "10:00:03", "GET /v1/orders", "200 in 41ms"],
  ["repeat", "10:00:04", "GET /v1/orders", "200 in 42ms"],
  ["warn", "10:02:30", "GET /v1/orders", "WARN 2384ms"],
  ["info", "10:02:31", "GET /v1/orders", "200 in 39ms"],
  ["error", "10:03:41", "POST /v1/payments", "ERROR 502 timeout"],
  ["info", "10:03:42", "GET /v1/orders", "200 in 40ms"],
];

// The bars are a visual aid for the illustrative sample, independent of the text layer.
const bars = Array.from({ length: 96 }, (_, i) => {
  const incident = [52, 53, 56, 75].includes(i);
  const height = incident ? 44 - i % 6 : 7 + (i * 17 + i * i) % 23;
  return <rect key={i} x={i * 5} y={48 - height} width="3" height={height}
    fill={incident ? "var(--ink)" : "var(--line-strong)"} />;
});

function LogTrace({ progress }) {
  return (
    <div className="log-trace" aria-hidden="true">
      <svg viewBox="0 0 480 48" preserveAspectRatio="none" shapeRendering="crispEdges">
        {bars}
        <rect width="480" height="48" fill="var(--surface-inset)" fillOpacity=".72"
          style={{ transform: `scaleX(${progress})` }} />
        {[52, 53, 56, 75].map(i => (
          <rect key={i} x={i * 5} y={4 + i % 6} width="3" height={44 - i % 6} fill="var(--ink)" />
        ))}
      </svg>
      <span style={{ transform: `scaleX(${progress})` }} />
    </div>
  );
}

function PromptPreview({ sample, progress }) {
  const { before, after, parts, compressed } = sample;
  return (
    <div className="prompt-preview">
      <div>
        <div className="prompt-caption">Original prompt <span>{before} tokens</span></div>
        <p>{parts.map(part => part.removed
          ? <del key={part.text}>{part.text}</del>
          : part.text)}</p>
      </div>
      <div className="prompt-meter" style={{ "--token-count": before }} aria-hidden="true">
        <span style={{ transform: `scaleX(${1 - (1 - after / before) * progress})` }} />
      </div>
      <div>
        <div className="prompt-caption">Compressed <span>{after} tokens</span></div>
        <p>{compressed}</p>
      </div>
    </div>
  );
}

function Hero({ navigate, sample, onSampleChange }) {
  const ref = useRef(null);
  const [scrollProgress, setProgress] = useState(null);
  const [showRaw, setShowRaw] = useState(false);
  const progress = scrollProgress ?? (showRaw ? 0 : 1);

  useLayoutEffect(() => {
    const hero = ref.current;
    const stage = hero.firstElementChild;
    let frame;
    function update() {
      frame = null;
      // CSS disables pinning on small screens and for reduced motion.
      const distance = hero.offsetHeight - stage.offsetHeight;
      if (distance <= 0) {
        setProgress(null);
        return;
      }
      const top = hero.getBoundingClientRect().top;
      const pin = parseFloat(getComputedStyle(stage).top);
      setProgress(Number.isFinite(pin) ? clamp((pin - top) / (distance * .9)) : null);
    }
    function schedule() {
      if (frame == null) frame = requestAnimationFrame(update);
    }
    const resize = new ResizeObserver(schedule);
    resize.observe(hero);
    resize.observe(stage);
    update();
    window.addEventListener("scroll", schedule, { passive: true });
    return () => {
      resize.disconnect();
      window.removeEventListener("scroll", schedule);
      cancelAnimationFrame(frame);
    };
  }, []);

  const isPrompt = sample.id === "prompt";
  const saved = sample.before - sample.after;
  const folded = Math.min(3, Math.floor(progress * 4));
  const state = progress === 1 ? "Compacted" : progress > 0 ? "Compacting" : "Raw log";

  return (
    <section className="premium-hero" ref={ref} aria-labelledby="home-heading">
      <div className="premium-hero-sticky site-width">
        <div className="premium-hero-copy">
          <span className="home-kicker"><i/> Prompts, logs and documents</span>
          <h1 id="home-heading">Compress prompts. <span>Cut token costs.</span></h1>
          <p>Toksnip trims filler from prompts, folds repeated log lines and pulls relevant passages from documents. Review every edit before you send it to your model.</p>
          <div className="premium-actions">
            <a className="button button-primary" href={`/compress?example=${sample.id}`} onClick={navigate}>Start free <Icon name="arrow" size={17}/></a>
            <a className="button button-secondary" href="/start#start-mcp" onClick={navigate}>Add to Claude / Cursor</a>
          </div>
          <a href="#savings" className="hero-estimate">Estimate monthly savings <Icon name="arrow" size={17} /></a>
          <p className="premium-trust"><Icon name="lock" size={15}/> No sign-up needed. You decide when to compress.</p>
        </div>
        <div className="premium-hero-stage" role="group" aria-label="Compression demo">
          <div className="premium-stage-chrome">
            <div className="log-tabs demo-tabs" role="group" aria-label="Compression example">
              <button aria-pressed={isPrompt} onClick={() => onSampleChange("prompt")}>Prompt</button>
              <button aria-pressed={!isPrompt} onClick={() => onSampleChange("logs")}>Server log</button>
            </div>
            <strong>{sample.file}</strong>
          </div>
          {isPrompt ? (
            <PromptPreview sample={sample} progress={scrollProgress ?? 1} />
          ) : (
            <div className="premium-stage-copy">
              {scrollProgress === null ? (
                <div className="log-tabs" role="group" aria-label="Log example">
                  <button aria-pressed={showRaw} onClick={() => setShowRaw(true)}>Raw</button>
                  <button aria-pressed={!showRaw} onClick={() => setShowRaw(false)}>Compressed</button>
                </div>
              ) : <small>{state} · {(sample.before - Math.round(saved * progress)).toLocaleString()} tokens</small>}
              <LogTrace progress={progress} />
              <div className="log-lines">
                {logRows.map(([type, time, event, details], i) => {
                  if (type === "repeat" && i <= folded) return null;
                  return (
                    <div className={`log-row is-${type}`} key={time}>
                      <span>{time}</span><b>{event}</b><code>{details}</code>
                    </div>
                  );
                })}
                {folded === 3 && (
                  <div className="log-summary">
                    <Icon name="check" size={16}/> Repeats grouped
                    <b>WARN + ERROR kept</b>
                  </div>
                )}
              </div>
            </div>
          )}
          <dl className="premium-stage-metrics">
            <div><dt>Tokens before</dt><dd>{sample.before.toLocaleString()}</dd></div>
            <div><dt>Tokens after</dt><dd>{sample.after.toLocaleString()}</dd></div>
            <div><dt>Saved</dt><dd>{(100 * saved / sample.before).toFixed(1)}%</dd></div>
          </dl>
          <div className="premium-stage-note">
            <span>{isPrompt ? "Rule-based cleanup" : "56-line log · Auto · Medium"} · GPT-4o tokenizer</span>
            <a href={`/compress?example=${sample.id}`} onClick={navigate}>{sample.action} <Icon name="arrow" size={16} /></a>
          </div>
        </div>
      </div>
    </section>
  );
}


const proof = [
  ["Prompts", "16.4%", "Fewer tokens in written instructions",
    "On the original prompts, the model followed 49% of instructions. Light pruning retained 101% of that score (95% interval 93–112%). The test couldn’t establish a gain or rule out a loss.",
    "IFEval · 271 prompts · LLMLingua-2 light · Qwen2.5 1.5B"],
  ["Logs", "1.2–94.2%", "Tokens saved across eight log samples",
    "Repeated Spark events shrank the most. OpenSSH barely changed. Every distinct warning and error message survived in these tests.",
    "LogHub · 2,000 lines per sample · Medium"],
  ["RAG context", "46.2%", "Fewer words in retrieved passages",
    "The reference answer was still in the text for 92.8% of questions. This checks whether the words survived. It doesn’t measure the model’s answer quality.",
    "SQuAD · 2,000 questions · Aggressive"],
];

function Evidence({ navigate }) {
  return (
    <section className="proof-story site-width" aria-labelledby="proof-title">
      <div className="proof-heading">
        <span className="home-kicker">Benchmark results</span>
        <h2 id="proof-title">How much can you cut?</h2>
        <p>Check the trade-off on a task like yours. Compare each method with the original input, then decide how much to trim.</p>
        <div className="proof-actions">
          <a className="button button-secondary" href="/benchmarks" onClick={navigate}>Compare methods <Icon name="arrow" size={16} /></a>
          <a className="home-text-link" href={REPOSITORY_URL + "/blob/main/docs/evidence.md"}>Read the study</a>
        </div>
      </div>
      <div>
        {proof.map(([label, result, title, detail, source]) => (
          <article className="proof-story-result" key={label}>
            <span>{label}</span>
            <strong>{result}</strong>
            <h3>{title}</h3>
            <p className="proof-story-detail">{detail}</p>
            <small>{source}</small>
          </article>
        ))}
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
    action: "Set up Claude or Cursor", href: "/start#start-mcp",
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
  ["Team", "250M", "Shared across 5 seats", ["Everything in Pro", "Individual API keys", "Team activity log"]],
];

function Pricing({ navigate, accounts, signedIn }) {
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
            <a className={`button ${i === 1 ? "button-primary" : "button-secondary"}`}
              href={accounts ? "/account" : i === 0 ? "/compress?example=prompt" : "/start#start-api"} onClick={navigate}>
              {i === 0 ? (signedIn ? "Dashboard" : "Start free") : accounts ? "View plans" : "API setup"}
            </a>
          </article>
        ))}
      </div>
    </section>
  );
}

export default function Home({ navigate, accounts, signedIn, openDraft }) {
  const [sampleId, setSampleId] = useState("prompt");
  const [heroId, setHeroId] = useState("prompt");
  const heroSample = samples.find(sample => sample.id === heroId);

  function selectDemo(id) {
    setHeroId(id);
    setSampleId(id);
  }

  useLayoutEffect(() => {
    // The browser may resolve the fragment before React mounts these sections.
    const section = window.location.hash.slice(1);
    if (section === "savings" || section === "pricing") {
      document.getElementById(section)?.scrollIntoView({ block: "start" });
    }
  }, []);

  return (
    <div className="premium-home">
      <Hero navigate={navigate} sample={heroSample} onSampleChange={selectDemo} />
      <div className="home-sticky-cta">
        <div className="site-width">
          <span><strong>Toksnip</strong> / Prompt compression</span>
          <div>
            <a href="#savings">Savings</a>
            <a href="#pricing">Plans</a>
            <a href="/start#start-mcp" onClick={navigate}>Add MCP</a>
          </div>
        </div>
      </div>
      <SavingsPreview navigate={navigate} openDraft={openDraft} sampleId={sampleId} onSampleChange={setSampleId} />
      <Evidence navigate={navigate} />
      <section className="control-section site-width">
        <div className="control-copy">
          <span className="home-kicker">Protected text</span>
          <h2>Lock the one thing AI must get right.</h2>
          <p>Highlight an order ID, an exact quote or a system rule. Choose Protect selection and Toksnip copies those characters byte for byte. The diff shows what changed around them.</p>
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
          <h2>How short can your next prompt be?</h2>
          <div className="premium-actions">
            <a className="button button-primary" href="/compress" onClick={navigate}>Compress my prompt <Icon name="arrow" size={17} /></a>
            {accounts && <a className="button button-secondary" href="/account" onClick={navigate}>Get API key</a>}
            <a className="button button-secondary" href="/start#start-mcp" onClick={navigate}>Add to Claude / Cursor</a>
          </div>
        </div>
      </section>
    </div>
  );
}
