import { useEffect, useRef, useState } from "react";
import "./HomeHero.css";
import "./HomeSections.css";
import "./HomeMotion.css";

const iconPaths = {
  terminal: <><path d="m4 6 6 6-6 6M13 18h7" /></>,
  tokens: <><rect x="3" y="4" width="8" height="6" rx="1.3" /><rect x="14" y="4" width="7" height="6" rx="1.3" /><rect x="3" y="14" width="5" height="6" rx="1.3" /><rect x="11" y="14" width="10" height="6" rx="1.3" /></>,
  compress: <><path d="M4 8h16M4 16h16M9 2l3 3 3-3M9 22l3-3 3 3" /></>,
  chart: <><path d="M4 4v16h16M8 15l4-4 3 2 5-6" /><circle cx="20" cy="7" r="1" /></>,
  lock: <><rect x="5" y="10" width="14" height="11" rx="2" /><path d="M8 10V7a4 4 0 0 1 8 0v3m-4 4v3" /></>,
  github: <path d="M9 19c-4.3 1.3-4.3-2.2-6-2.7m12 5v-3.4c0-1 .1-1.3-.5-2 2.8-.3 5.7-1.4 5.7-6.2 0-1.4-.5-2.5-1.3-3.4.1-.3.6-1.6-.2-3.4 0 0-1-.3-3.5 1.3a12 12 0 0 0-6.4 0C6.5 2.6 5.5 3 5.5 3c-.8 1.8-.3 3.1-.2 3.4C4.5 7.3 4 8.4 4 9.8c0 4.8 2.9 5.9 5.7 6.2-.5.5-.7 1.1-.7 2v3.3" />,
};

export function Icon({ name, size = 22 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {iconPaths[name]}
    </svg>
  );
}

const workflows = [
  { name: "See the prompt", path: "/analyze", icon: "tokens", label: "Analyze", detail: "Compare tokenizer families, inspect every boundary, and surface patterns that waste context." },
  { name: "Cut with control", path: "/compress", icon: "compress", label: "Compress", detail: "Lock exact text, choose a method, and inspect every removal before copying the result." },
  { name: "Prove the tradeoff", path: "/benchmarks", icon: "chart", label: "Benchmark", detail: "Measure savings against answer quality with baselines, sample sizes, seeds, and confidence intervals." },
];

function AnalyzeStage() {
  return (
    <div className="stage-analyze">
      <div className="stage-prompt-line" aria-label="Please, kindly summarize the report in order to save time.">
        {preview.original.map((piece, index) => <span key={index}>{piece}</span>)}
      </div>
      <div className="stage-tokenizer-table">
        <div><span>OpenAI GPT-5.x / GPT-4o</span><strong>12 tokens</strong><i style={{ "--fill": "74%" }} /></div>
        <div><span>Qwen 3</span><strong>12 tokens</strong><i style={{ "--fill": "74%" }} /></div>
        <div><span>BERT WordPiece</span><strong>14 tokens</strong><i style={{ "--fill": "88%" }} /></div>
      </div>
    </div>
  );
}

function CompressStage() {
  return (
    <div className="stage-compress">
      <div className="stage-copy-block">
        <span>Original · 12 tokens</span>
        <p>Please, <del>kindly</del> summarize the report <del>in order</del> to save time.</p>
      </div>
      <div className="stage-compress-rail" aria-hidden="true"><span /><strong>25% smaller</strong></div>
      <div className="stage-copy-block is-output">
        <span>Preview · 9 tokens</span>
        <p>Summarize <mark>the report</mark> to save time.</p>
      </div>
      <div className="stage-protection"><Icon name="lock" size={15} /> Protected span copied exactly</div>
    </div>
  );
}

function BenchmarkStage() {
  return (
    <div className="stage-benchmark">
      <div className="stage-benchmark-head"><span>SQuAD · F1 retained</span><strong>Baseline 0.888</strong></div>
      <div className="stage-plot" aria-label="Recorded SQuAD benchmark comparison">
        <i className="stage-grid-line is-100"><span>100%</span></i>
        <i className="stage-grid-line is-75"><span>75%</span></i>
        <i className="stage-grid-line is-50"><span>50%</span></i>
        <svg viewBox="0 0 520 180" role="img" aria-label="Query-aware selection 92.7%, safe LM pruning 80.4%, random drop 55.5%">
          <path d="M42 26 L252 47 L478 67" className="stage-series is-query" />
          <path d="M42 26 L252 76 L478 103" className="stage-series is-safe" />
          <path d="M42 26 L252 118 L478 147" className="stage-series is-random" />
          <g className="stage-points"><circle cx="42" cy="26" r="5" /><circle cx="252" cy="47" r="5" /><circle cx="478" cy="67" r="5" /><circle cx="252" cy="76" r="5" /><circle cx="478" cy="103" r="5" /><circle cx="252" cy="118" r="5" /><circle cx="478" cy="147" r="5" /></g>
        </svg>
      </div>
      <div className="stage-legend"><span>Query-aware 92.7%</span><span>Safe LM 80.4%</span><span>Random 55.5%</span></div>
      <small>200 examples · DistilBERT · seed 0 · 95% CIs available</small>
    </div>
  );
}

const stageViews = { analyze: <AnalyzeStage />, compress: <CompressStage />, benchmarks: <BenchmarkStage /> };

function ProductTheater({ navigate }) {
  const [active, setActive] = useState("analyze");
  const selected = workflows.find((workflow) => workflow.path.includes(active === "benchmarks" ? "benchmarks" : active));

  return (
    <div className="home-product-theater" data-scroll-reveal>
      <div className="home-product-nav" role="group" aria-label="Product preview mode">
        {workflows.map((tool) => {
          const id = tool.path.slice(1);
          return (
            <button type="button" key={id} aria-pressed={active === id} onClick={() => setActive(id)}>
              <span><Icon name={tool.icon} size={19} /> {tool.label}</span>
              <small>{tool.name}</small>
            </button>
          );
        })}
      </div>
      <div className="home-product-screen" data-stage-mode={active}>
        <div className="home-product-screenbar">
          <span className="home-window-controls" aria-hidden="true"><i /><i /><i /></span>
          <strong>toksnip / {active}</strong>
          <span>Product preview</span>
        </div>
        <div className="home-product-screenbody" key={active}>{stageViews[active]}</div>
        <div className="home-product-footer">
          <p>{selected.detail}</p>
          <a href={selected.path} onClick={navigate}>Open {selected.label}</a>
        </div>
      </div>
    </div>
  );
}

const trustSignals = [
  ["8", "tokenizer families"],
  ["Byte-for-byte", "protected spans"],
  ["Consent-first", "local MCP"],
  ["Evidence", "not quality guesses"],
];

const useCases = [
  {
    label: "Logs and stack traces",
    title: "Paste the whole log, not the last 50 lines.",
    detail: "Repeated lines collapse into one with a count. Every distinct warning and error stays, with the lines around it, and so does the one request that took 40 seconds among thousands that took 40 milliseconds.",
    href: "/compress",
    action: "Compress a log",
  },
  {
    label: "Documents with a question",
    title: "Send the part of the document that answers it.",
    detail: "Upload a PDF, Word file or notes and end with your question. Toksnip keeps the sentences that matter for it; in a 2,000-question SQuAD test the answer was still in the shortened text 96% of the time, with 28% fewer words.",
    href: "/compress",
    action: "Upload a document",
  },
  {
    label: "Agents and pipelines",
    title: "Trim every call your code makes.",
    detail: "Call the API with a key, or wrap your OpenAI or Anthropic client in two lines. System prompts stay byte-for-byte so provider prompt caching keeps working, and your account shows what you saved.",
    href: "/docs#api",
    action: "Read the API guide",
  },
];

const traceSteps = [
  {
    label: "Token map",
    title: "See the boundaries before changing the text.",
    detail: "Compare the same prompt across tokenizer families and find the phrases consuming context.",
    output: "8 tokenizer families",
  },
  {
    label: "Protection",
    title: "Lock the text that must survive exactly.",
    detail: "System rules, names, numbers, code, and user-selected spans stay byte-for-byte intact.",
    output: "Exact spans copied",
  },
  {
    label: "Compression",
    title: "Choose the method for the prompt shape.",
    detail: "Use deterministic rules, query-aware selection, or the local model lab—never an unexplained hidden call.",
    output: "Method stays visible",
  },
  {
    label: "Review",
    title: "Inspect the diff before anything leaves the tool.",
    detail: "Removed text, risk flags, and token counts remain visible. Copying or sending is always your decision.",
    output: "Preview only",
  },
];

const runtimes = [
  {
    label: "Hosted web",
    title: "Fast inspection",
    detail: "Tokenizer comparison, lint, rule cleanup, query-aware selection, and recorded benchmark evidence.",
    status: "Live",
    capabilities: ["Analyze", "Rule cleanup", "Query-aware"],
  },
  {
    label: "Local stack",
    title: "Full model lab",
    detail: "Run LM, question-conditioned, and hybrid methods locally when the optional ML dependencies are installed.",
    status: "Full control",
    capabilities: ["LM pruning", "Qwen scorer", "Hybrid"],
  },
  {
    label: "MCP runtime",
    title: "Agent-side preview",
    detail: "Rules and query-first compression in a compact local runtime. Toksnip never submits the result for you.",
    status: "Local",
    capabilities: ["Analyze", "Preview", "Never submits"],
  },
];

const preview = {
  original: ["Please", ",", " kindly", " summarize", " the", " report", " in", " order", " to", " save", " time", "."],
  compressed: ["Summ", "ar", "ize", " the", " report", " to", " save", " time", "."],
};

function CompressionPreview() {
  const [version, setVersion] = useState("compressed");
  const tokens = preview[version];

  return (
    <section className="home-demo" aria-label="Rule-based compression example">
      <div className="home-demo-top">
        <strong><Icon name="terminal" size={17} /> Compression example</strong>
        <span className="home-demo-counter">o200k_base</span>
      </div>
      <div className="home-demo-body">
        <dl className="home-demo-metrics">
          <div>
            <dt>Original</dt>
            <dd>12 <span>tokens</span></dd>
          </div>
          <div>
            <dt>Compressed</dt>
            <dd>9 <span>tokens</span></dd>
          </div>
          <div className="home-demo-saving">
            <dt>Reduction</dt>
            <dd>25<span>%</span></dd>
          </div>
        </dl>
        <div className="home-demo-toggle" role="group" aria-label="Prompt version">
          {Object.keys(preview).map((name) => (
            <button type="button" key={name} aria-pressed={version === name} onClick={() => setVersion(name)}>
              {name === "original" ? "Original" : "Compressed"}
            </button>
          ))}
        </div>
        <div className="home-demo-result" aria-live="polite" aria-atomic="true" data-preview-version={version}>
          <span className="home-demo-count">{tokens.length} tokens</span>
          <div className="home-demo-comparison">
            {Object.entries(preview).map(([name, pieces]) => (
              <div key={name} className="home-demo-chips" data-demo-copy={name} role="img"
                aria-label={pieces.join("")} aria-hidden={name !== version || undefined}>
                {pieces.map((piece, index) => (
                  <span key={index} aria-hidden="true">{piece}</span>
                ))}
              </div>
            ))}
          </div>
        </div>
        <div className="home-demo-note"><Icon name="lock" size={16} /> <span>Preserved exactly: <code>the report</code></span></div>
      </div>
    </section>
  );
}

const evidence = [
  { name: "Query-aware selection", retained: 92.7, saved: 30.8, interval: "88.0–97.3%", color: "white" },
  { name: "Safe LM pruning", retained: 80.4, saved: 30.5, interval: "75.4–85.7%", color: "silver" },
  { name: "Random drop", retained: 55.5, saved: 36.9, interval: "49.3–62.0%", color: "gray" },
];

export default function Home({ navigate }) {
  const home = useRef(null);

  useEffect(() => {
    const root = home.current;
    const targets = [...root.querySelectorAll("[data-scroll-reveal]")];
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (reducedMotion || !window.IntersectionObserver) return undefined;

    targets.forEach((target) => target.setAttribute("data-reveal-pending", ""));
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        entry.target.removeAttribute("data-reveal-pending");
        entry.target.setAttribute("data-reveal-visible", "");
        observer.unobserve(entry.target);
      });
    }, { rootMargin: "0px 0px -10%", threshold: 0.12 });

    targets.forEach((target) => observer.observe(target));
    return () => observer.disconnect();
  }, []);

  return (
    <div className="home" ref={home}>
      <section className="home-hero site-width" aria-labelledby="home-heading">
        <span className="home-hero-wordmark" aria-hidden="true">TOKSNIP</span>
        <div className="home-hero-atmosphere" aria-hidden="true">
          <div className="home-hero-sculpture-wrap">
            <img className="home-hero-sculpture" src="/token-sculpture.webp" alt="" width="1024" height="1024" fetchPriority="high" />
          </div>
          <span className="home-hero-orbit home-hero-orbit-one" />
          <span className="home-hero-orbit home-hero-orbit-two" />
        </div>
        <div className="home-hero-copy" data-intro-motion>
          <div className="home-availability"><span aria-hidden="true" /> For logs, documents and agent pipelines</div>
          <h1 id="home-heading">Make every token <span>earn its place.</span></h1>
          <p>Toksnip shrinks the long text you send to AI models: logs, documents with a question, tool output. It shows exactly what it removed, keeps what you protect, and never sends anything on for you.</p>
          <div className="home-hero-actions">
            <a href="/compress?example=logs" onClick={navigate} className="button button-primary">Try it on a log</a>
            <a href="/start" onClick={navigate} className="button button-secondary">Get started</a>
          </div>
          <p className="home-hero-trust">No automatic forwarding · No single-prompt quality claims · Protected text stays intact</p>
        </div>
        <div className="home-hero-visual" data-intro-motion>
          <CompressionPreview />
        </div>
      </section>

      <section className="home-proof site-width" aria-label="Product trust signals" data-scroll-reveal>
        {trustSignals.map(([value, label]) => <div key={label}><strong>{value}</strong><span>{label}</span></div>)}
      </section>

      <section className="home-usecases site-width" aria-labelledby="usecases-heading">
        <div className="home-section-heading" data-scroll-reveal>
          <span className="home-kicker">Where it pays off</span>
          <h2 id="usecases-heading">Long inputs are where the tokens go.</h2>
        </div>
        <div className="home-usecase-grid" role="list">
          {useCases.map((item) => (
            <article className="home-usecase" role="listitem" key={item.label} data-scroll-reveal>
              <span className="home-kicker">{item.label}</span>
              <h3>{item.title}</h3>
              <p>{item.detail}</p>
              <a href={item.href} onClick={navigate}>{item.action} →</a>
            </article>
          ))}
        </div>
      </section>

      <section className="home-workflows site-width" aria-labelledby="workflow-heading">
        <div className="home-section-heading home-section-heading-split" data-scroll-reveal>
          <div><span className="home-kicker">The product loop</span><h2 id="workflow-heading">See it. Shrink it. Test it.</h2></div>
          <p>Inspect first, protect what matters, and measure the consequence against a real baseline.</p>
        </div>
        <ProductTheater navigate={navigate} />
      </section>

      <section className="home-trace site-width" aria-labelledby="trace-heading">
        <div className="home-trace-heading" data-scroll-reveal>
          <span className="home-kicker">Inside a compression pass</span>
          <h2 id="trace-heading">Nothing disappears silently.</h2>
          <p>Toksnip turns prompt compression into a reviewable engineering step. Every decision stays attached to the text that produced it.</p>
          <span className="home-trace-note">The trace below explains the workflow; it is not a quality score for one prompt.</span>
        </div>
        <div className="home-trace-flow" role="list" aria-label="Compression review stages">
          {traceSteps.map((step) => (
            <article className="home-trace-step" role="listitem" key={step.label} data-scroll-reveal>
              <div className="home-trace-step-label"><span>{step.label}</span><strong>{step.output}</strong></div>
              <div><h3>{step.title}</h3><p>{step.detail}</p></div>
            </article>
          ))}
        </div>
      </section>

      <section className="home-evidence site-width" aria-labelledby="evidence-heading" data-scroll-reveal>
        <div className="home-evidence-copy">
          <span className="home-kicker">Measured, not implied</span>
          <h2 id="evidence-heading">Savings mean nothing without the baseline.</h2>
          <p>In this 200-example SQuAD run, question-aware sentence selection retained 92.7% of the original F1 score while saving 30.8% of tokens. Results differ by task, answer model, and method.</p>
          <a href="/benchmarks" className="button button-secondary" onClick={navigate}>Read the benchmark</a>
        </div>
        <div className="home-evidence-chart">
          <div className="home-chart-head"><strong>SQuAD · F1 retained</strong><span>200 examples · DistilBERT</span></div>
          {evidence.map((row) => (
            <div className="home-benchmark-row" key={row.name}>
              <div><span>{row.name}</span><strong>{row.retained}%</strong></div>
              <div className="home-benchmark-track" aria-hidden="true"><span className={`is-${row.color}`} style={{ width: `${row.retained}%` }} /></div>
              <small>{row.saved}% tokens saved · 95% CI {row.interval}</small>
            </div>
          ))}
          <p>Uncompressed baseline F1 0.888 · Seed 0</p>
        </div>
      </section>

      <section className="home-runtime site-width" aria-labelledby="runtime-heading">
        <div className="home-runtime-heading" data-scroll-reveal>
          <span className="home-kicker">Choose the right surface</span>
          <h2 id="runtime-heading">Clear boundaries.<br />No hidden model calls.</h2>
          <p>The hosted product stays fast and predictable. Model-heavy experiments remain local until they have durable inference infrastructure.</p>
          <div className="home-runtime-assurance"><Icon name="lock" size={17} /><span>Your prompt only goes where you explicitly send it.</span></div>
        </div>
        <div className="home-runtime-grid" role="list" aria-label="Toksnip runtime options">
          {runtimes.map((runtime) => (
            <article className="home-runtime-card" key={runtime.label} role="listitem" data-scroll-reveal>
              <div className="home-runtime-card-top"><span>{runtime.label}</span><strong>{runtime.status}</strong></div>
              <div className="home-runtime-card-copy"><h3>{runtime.title}</h3><p>{runtime.detail}</p></div>
              <ul aria-label={`${runtime.label} capabilities`}>
                {runtime.capabilities.map((capability) => <li key={capability}>{capability}</li>)}
              </ul>
            </article>
          ))}
        </div>
      </section>

      <section className="home-developer site-width" aria-labelledby="developer-heading">
        <div className="home-developer-head" data-scroll-reveal>
          <span className="home-kicker">Built for the developer loop</span>
          <h2 id="developer-heading">A product when you want one.<br />Infrastructure when you need it.</h2>
          <p>Use Toksnip in the browser, call the API with a key, wrap your model client with the Python SDK, or add the MCP server to Claude, Cursor or VS Code.</p>
        </div>
        <div className="home-terminal" data-scroll-reveal aria-label="Local MCP server example">
          <div><span /><span /><span /><strong>toksnip-mcp</strong></div>
          <pre><code><span>$</span> claude mcp add toksnip -- uvx --from toksnip toksnip-mcp{"\n\n"}<em>ready</em> list_tokenizers{"\n"}<em>ready</em> analyze_prompt{"\n"}<em>ready</em> compress_prompt <small># preview only, works offline</small></code></pre>
          <p><Icon name="lock" size={16} /> No paste, replace, forward, or submit tool.</p>
        </div>
      </section>

      <section className="home-end site-width" aria-labelledby="home-end-heading" data-scroll-reveal>
        <div><span className="home-kicker">Start with the prompt in front of you</span><h2 id="home-end-heading">Know what every token is doing.</h2><p>Analyze anonymously in the browser. Save only when you choose to.</p></div>
        <div className="home-end-actions">
          <a href="/analyze" onClick={navigate} className="button button-primary">Analyze a prompt</a>
          <a href="/docs#mcp-direction" onClick={navigate} className="button button-secondary">Set up MCP</a>
        </div>
      </section>
    </div>
  );
}
