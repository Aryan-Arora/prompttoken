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
  { name: "Analyze", path: "/analyze", icon: "tokens", detail: "See token boundaries, compare tokenizers, and find avoidable tokens in your prompt." },
  { name: "Compress", path: "/compress", icon: "compress", detail: "Choose what to keep exactly as written. Compare the shorter prompt with your original." },
  { name: "Benchmarks", path: "/benchmarks", icon: "chart", detail: "Compare token savings and answer quality across datasets and compression methods." },
];

const productSurfaces = [
  {
    eyebrow: "Available now",
    title: "Developer workspace",
    detail: "Inspect token boundaries, protect exact text, compress prompts, and review every change in the web or Mac app.",
  },
  {
    eyebrow: "Available now",
    title: "Local API",
    detail: "Use the FastAPI service from scripts and internal tools. Prompt processing stays on the backend you control.",
  },
  {
    eyebrow: "Available now",
    title: "Consent-first MCP",
    detail: "Analyze prompts and preview compression from compatible coding agents without automatically replacing or submitting text.",
  },
  {
    eyebrow: "Evidence layer",
    title: "Evaluation",
    detail: "Measure savings against answer quality on benchmark runs before adopting a compression method.",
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

let heroSeen = false;

export default function Home({ navigate }) {
  const content = useRef(null);
  const [animateHero] = useState(() => !heroSeen && !window.matchMedia("(prefers-reduced-motion: reduce)").matches);

  useEffect(() => {
    heroSeen = true;
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    if (!window.IntersectionObserver || motion.matches) return;

    const targets = [...content.current.querySelectorAll("[data-scroll-reveal]")]
      .filter((element) => element.getBoundingClientRect().top >= window.innerHeight);
    const observer = new IntersectionObserver((entries) => {
      for (const { target, isIntersecting } of entries) {
        if (!isIntersecting) continue;
        target.removeAttribute("data-reveal-pending");
        observer.unobserve(target);
      }
    }, { rootMargin: "0px 0px -6% 0px" });

    for (const target of targets) {
      target.setAttribute("data-reveal-pending", "");
      observer.observe(target);
    }

    function revealAll() {
      observer.disconnect();
      for (const target of targets) target.removeAttribute("data-reveal-pending");
    }

    function onMotionChange(event) {
      if (event.matches) revealAll();
    }

    motion.addEventListener?.("change", onMotionChange);
    return () => {
      motion.removeEventListener?.("change", onMotionChange);
      revealAll();
    };
  }, []);

  return (
    <div ref={content}>
      <section className="home-hero site-width" aria-labelledby="home-heading">
        <div className="home-hero-atmosphere" aria-hidden="true">
          <div className="home-hero-sculpture-wrap">
            <img className="home-hero-sculpture" src="/token-sculpture.webp" alt="" width="1024" height="1024" fetchPriority="high" />
          </div>
          <span className="home-hero-orbit home-hero-orbit-one" />
          <span className="home-hero-orbit home-hero-orbit-two" />
        </div>
        <div className="home-hero-copy">
          <div className="home-availability"><span aria-hidden="true" /> Live web app · Local MCP</div>
          <h1 id="home-heading">Make your prompts <span>smaller.</span></h1>
          <p>Inspect how prompts tokenize, remove avoidable text, and review exactly what changed—before anything reaches your model.</p>
          <div className="home-hero-actions">
            <a href="/analyze" onClick={navigate} className="button button-primary">Analyze a prompt</a>
            <a href="/benchmarks" onClick={navigate} className="button button-secondary">Explore benchmarks</a>
          </div>
          <p className="home-hero-trust">No automatic forwarding. No single-prompt quality claims. Protected text stays byte-for-byte intact.</p>
        </div>
        <div className="home-hero-visual" data-intro-motion={animateHero || undefined}>
          <CompressionPreview />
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

      <section className="home-workflows site-width" aria-labelledby="workflow-heading">
        <div className="home-section-heading" data-scroll-reveal>
          <h2 id="workflow-heading">From tokens to tradeoffs</h2>
        </div>
        <div className="home-tool-grid">
          {workflows.map((tool) => (
            <a className="home-tool-card" href={tool.path} onClick={navigate} key={tool.path} data-scroll-reveal>
              <span className="home-tool-icon"><Icon name={tool.icon} size={24} /></span>
              <h3>{tool.name}</h3>
              <p>{tool.detail}</p>
            </a>
          ))}
        </div>
      </section>

      <section className="home-platform site-width" aria-labelledby="platform-heading">
        <div className="home-platform-heading" data-scroll-reveal>
          <span className="home-kicker">Product direction</span>
          <h2 id="platform-heading">One compression engine.<br />Every developer workflow.</h2>
          <p>Toksnip is prompt infrastructure, not a single-use RAG utility. Use the interface directly, call the local API, or connect the consent-first MCP runtime to compatible agents.</p>
        </div>
        <div className="home-surface-grid">
          {productSurfaces.map((surface) => (
            <article className="home-surface-card" key={surface.title} data-scroll-reveal>
              <span>{surface.eyebrow}</span>
              <h3>{surface.title}</h3>
              <p>{surface.detail}</p>
            </article>
          ))}
        </div>
        <p className="home-platform-note" data-scroll-reveal>
          RAG context compression is one use case. System prompts, tool instructions, agent context, API payloads, and CI regression checks are equally in scope.
        </p>
      </section>

      <section className="home-evidence site-width" aria-labelledby="evidence-heading" data-scroll-reveal>
        <div className="home-evidence-copy">
          <h2 id="evidence-heading">See what compression changes</h2>
          <p>In this 200-example SQuAD run, question-aware sentence selection retained 92.7% of the original F1 score while saving 30.8% of tokens. Results differ by task, model, and method.</p>
          <a href="/benchmarks" className="button button-secondary" onClick={navigate}>Read the benchmark</a>
        </div>
        <div className="home-evidence-chart">
          <div className="home-chart-head">
            <strong>SQuAD · F1 retained</strong>
            <span>200 examples · DistilBERT</span>
          </div>
          {evidence.map((row) => (
            <div className="home-benchmark-row" key={row.name}>
              <div><span>{row.name}</span><strong>{row.retained}%</strong></div>
              <div className="home-benchmark-track" aria-hidden="true"><span className={`is-${row.color}`} style={{ width: `${row.retained}%` }} /></div>
              <small>{row.saved}% tokens saved · 95% CI {row.interval}</small>
            </div>
          ))}
          <p>Uncompressed F1 0.888 · Seed 0</p>
        </div>
      </section>

      <section className="home-end site-width" aria-labelledby="home-end-heading" data-scroll-reveal>
        <div>
          <h2 id="home-end-heading">Ready to shorten a prompt?</h2>
          <p>Try the built-in sample or paste a prompt of your own.</p>
        </div>
        <div className="home-end-actions">
          <a href="/compress" onClick={navigate} className="button button-primary">Open Compress</a>
          <a href="/docs#mcp-direction" onClick={navigate} className="button button-secondary">Set up MCP</a>
        </div>
      </section>
    </div>
  );
}
