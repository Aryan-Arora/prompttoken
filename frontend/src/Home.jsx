import { useEffect, useRef, useState } from "react";
import "./HomeHero.css";
import "./HomeSections.css";
import "./HomeMotion.css";

const iconPaths = {
  terminal: <><path d="m4 6 6 6-6 6M13 18h7" /></>,
  tokens: <><rect x="3" y="4" width="8" height="6" rx="1.3" /><rect x="14" y="4" width="7" height="6" rx="1.3" /><rect x="3" y="14" width="5" height="6" rx="1.3" /><rect x="11" y="14" width="10" height="6" rx="1.3" /></>,
  compress: <><path d="M4 8h16M4 16h16M9 2l3 3 3-3M9 22l3-3 3 3" /></>,
  chart: <><path d="M4 4v16h16M8 15l4-4 3 2 5-6" /><circle cx="20" cy="7" r="1" /></>,
  layers: <><path d="m12 3 9 5-9 5-9-5 9-5ZM3 12l9 5 9-5M3 16l9 5 9-5" /></>,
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
  { name: "Analyze", path: "/analyze", icon: "tokens", color: "white", verb: "Inspect tokens", detail: "Compare eight tokenizers and see which pieces of your prompt use the most tokens." },
  { name: "Compress", path: "/compress", icon: "compress", color: "gray", verb: "Trim a prompt", detail: "Cut repeated text, lock the parts that matter, and review the changes." },
  { name: "Benchmarks", path: "/benchmarks", icon: "chart", color: "silver", verb: "Explore results", detail: "Measure token savings against answer quality on real datasets." },
];

const previewTokens = ["Summ", "ar", "ize", " the", " report", " to", " save", " time", "."];

function CompressionPreview() {
  const [compressed, setCompressed] = useState(true);

  return (
    <section className="home-demo" aria-label="Rule-based compression example">
      <div className="home-demo-top">
        <strong><Icon name="terminal" size={17} /> Compression preview</strong>
        <span className="home-demo-counter">o200k_base</span>
      </div>
      <div className="home-demo-controls">
        <div className="home-demo-toggle" role="group" aria-label="Prompt version">
          <button type="button" aria-pressed={!compressed} onClick={() => setCompressed(false)}>Original</button>
          <button type="button" aria-pressed={compressed} onClick={() => setCompressed(true)}>Compressed</button>
        </div>
        <span className="home-demo-savings">25% fewer tokens</span>
      </div>
      <div className="home-demo-result" aria-live="polite">
        <span className="home-demo-count">{compressed ? "9 tokens" : "12 tokens"}</span>
        {compressed ? (
          <div className="home-demo-chips" role="img" aria-label="Summarize the report to save time.">
            {previewTokens.map((piece, index) => (
              <span key={index} aria-hidden="true">{piece}</span>
            ))}
          </div>
        ) : (
          <code><del>Please, kindly</del> summarize the report <del>in order</del> to save time.</code>
        )}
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
  const content = useRef(null);

  useEffect(() => {
    if (!window.IntersectionObserver || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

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
    return () => {
      observer.disconnect();
      for (const target of targets) target.removeAttribute("data-reveal-pending");
    };
  }, []);

  return (
    <div ref={content}>
      <section className="home-hero site-width" aria-labelledby="home-heading">
        <div className="home-hero-copy">
          <span className="home-kicker"><Icon name="layers" size={17} /> Open-source prompt toolkit</span>
          <h1 id="home-heading">Less prompt. <span>More signal.</span></h1>
          <p>See how models break up your prompts, cut tokens, and measure what happens to answer quality.</p>
          <div className="home-hero-actions">
            <a href="/analyze" onClick={navigate} className="button button-primary">Analyze a prompt</a>
            <a href="/benchmarks" onClick={navigate} className="button button-secondary">View benchmarks</a>
          </div>
        </div>
        <div className="home-hero-visual">
          <img className="home-hero-art" src="/token-sculpture.webp" alt="" width="1024" height="1024" fetchPriority="high" />
          <CompressionPreview />
        </div>
      </section>

      <section className="home-workflows site-width" aria-labelledby="workflow-heading">
        <div className="home-section-heading" data-scroll-reveal>
          <span className="home-kicker">The workspace</span>
          <h2 id="workflow-heading">See it. Shrink it. Test it.</h2>
        </div>
        <div className="home-tool-grid">
          {workflows.map((tool) => (
            <a className={`home-tool-card is-${tool.color}`} href={tool.path} onClick={navigate} key={tool.path} data-scroll-reveal>
              <span className="home-tool-icon"><Icon name={tool.icon} size={24} /></span>
              <h3>{tool.name}</h3>
              <p>{tool.detail}</p>
              <span className="home-tool-link">{tool.verb}</span>
            </a>
          ))}
        </div>
      </section>

      <section className="home-evidence site-width" aria-labelledby="evidence-heading" data-scroll-reveal>
        <div className="home-evidence-copy">
          <span className="home-kicker">From the benchmarks</span>
          <h2 id="evidence-heading">How much quality survives?</h2>
          <p>On this SQuAD run, selecting sentences by relevance preserved more answer quality than pruning words at similar token savings.</p>
          <a href="/benchmarks" className="button button-secondary" onClick={navigate}>Explore benchmark results</a>
        </div>
        <div className="home-evidence-chart">
          <div className="home-chart-head">
            <strong>SQuAD · F1 retained</strong>
            <span>200 examples · seed 0</span>
          </div>
          {evidence.map((row) => (
            <div className="home-benchmark-row" key={row.name}>
              <div><span>{row.name}</span><strong>{row.retained}%</strong></div>
              <div className="home-benchmark-track" aria-hidden="true"><span className={`is-${row.color}`} style={{ width: `${row.retained}%` }} /></div>
              <small>{row.saved}% tokens saved · 95% CI {row.interval}</small>
            </div>
          ))}
          <p>DistilBERT uncompressed baseline F1 · 0.888</p>
        </div>
      </section>

      <section className="home-end site-width" aria-labelledby="home-end-heading" data-scroll-reveal>
        <h2 id="home-end-heading">Bring your own prompt.</h2>
        <a href="/analyze" onClick={navigate} className="button button-primary">Open Analyze</a>
      </section>
    </div>
  );
}
