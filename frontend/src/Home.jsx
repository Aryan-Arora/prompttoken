const iconPaths = {
  brand: <><path d="m6 5-4 7 4 7M18 5l4 7-4 7M14 5l-4 14" /></>,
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
  { name: "Analyze", path: "/analyze", icon: "tokens", color: "violet", verb: "Inspect tokens", detail: "See exactly how your text splits across eight local tokenizer options." },
  { name: "Compress", path: "/compress", icon: "compress", color: "peach", verb: "Trim a prompt", detail: "Remove excess text, lock important spans, and inspect each change." },
  { name: "Benchmarks", path: "/benchmarks", icon: "chart", color: "mint", verb: "Explore results", detail: "Compare token savings with answer quality across real datasets." },
];

function CompressionPreview() {
  return (
    <figure className="hero-preview" aria-label="Rule-based compression example using the OpenAI o200k_base tokenizer">
      <div className="preview-grid" />
      <div className="demo-window">
        <div className="demo-bar">
          <div className="demo-title"><Icon name="terminal" size={15} /> Compression preview</div>
          <span>o200k_base</span>
        </div>
        <div className="demo-body">
          <div className="demo-caption"><span>ORIGINAL PROMPT</span><span>12 tokens</span></div>
          <div className="demo-snippet demo-original">
            <s>Please, kindly</s> summarize the report <s>in order</s> to save time.
          </div>
          <div className="demo-caption"><span>COMPRESSED PROMPT</span><span>9 tokens</span></div>
          <div className="demo-snippet demo-compressed">
            {["Summ", "ar", "ize", " the", " report", " to", " save", " time", "."].map((piece, i) => (
              <span key={i} className={`demo-token token-tone-${i % 4}`}>{piece}</span>
            ))}
          </div>
        </div>
        <div className="demo-footer">
          <span><span className="demo-status" /> <span>Rule-based compression</span></span>
          <strong>25% fewer tokens</strong>
        </div>
      </div>
    </figure>
  );
}

const evidence = [
  { name: "Query-aware selection", retained: 92.7, saved: 30.8, interval: "88.0–97.3%", color: "violet" },
  { name: "Safe LM pruning", retained: 80.4, saved: 30.5, interval: "75.4–85.7%", color: "blue" },
  { name: "Random drop", retained: 55.5, saved: 36.9, interval: "49.3–62.0%", color: "gray" },
];

export default function Home({ navigate }) {
  return (
    <>
      <section className="hero site-width" aria-labelledby="home-heading">
        <div className="hero-copy">
          <span className="hero-label"><Icon name="layers" size={15} /> Prompt engineering toolkit</span>
          <h1 id="home-heading">Make every<br />token <span>count.</span></h1>
          <p>See how models read your prompts, trim what they don’t need, and measure what gets lost.</p>
          <div className="hero-actions">
            <a href="/analyze" onClick={navigate} className="button button-primary">Analyze a prompt</a>
            <a href="/benchmarks" onClick={navigate} className="button button-secondary">View benchmarks</a>
          </div>
        </div>
        <CompressionPreview />
      </section>

      <section className="workflows site-width" aria-labelledby="workflow-heading">
        <div className="section-heading">
          <span className="eyebrow">THE WORKSPACE</span>
          <h2 id="workflow-heading">From prompt to proof.</h2>
          <p>Inspect the input, make a targeted edit, and check how it performs.</p>
        </div>
        <div className="workflow-grid">
          {workflows.map((tool) => (
            <a className="workflow-card" href={tool.path} onClick={navigate} key={tool.path}>
              <span className={`tool-icon tool-${tool.color}`}><Icon name={tool.icon} /></span>
              <h3>{tool.name}</h3>
              <p>{tool.detail}</p>
              <span className="workflow-link">{tool.verb}</span>
            </a>
          ))}
        </div>
      </section>

      <section className="evidence site-width" aria-labelledby="evidence-heading">
        <div className="evidence-copy">
          <span className="eyebrow">FROM THE BENCHMARKS</span>
          <h2 id="evidence-heading">How much quality survives?</h2>
          <p>On one SQuAD run, removing whole sentences by relevance preserved more answer quality than pruning individual words at similar token savings.</p>
          <a href="/benchmarks" className="button button-secondary" onClick={navigate}>Explore benchmark results</a>
        </div>
        <div className="evidence-figure">
          <div className="evidence-figure-heading">
            <strong>SQuAD · F1 retained</strong>
            <span>200 examples · seed 0</span>
          </div>
          {evidence.map((row) => (
            <div className="evidence-row" key={row.name}>
              <div><span>{row.name}</span><strong>{row.retained}%</strong></div>
              <div className="evidence-track"><span className={`evidence-bar is-${row.color}`} style={{ width: `${row.retained}%` }} /></div>
              <small>{row.saved}% tokens saved · 95% CI {row.interval}</small>
            </div>
          ))}
          <p>DistilBERT uncompressed baseline F1 · 0.888</p>
        </div>
      </section>
    </>
  );
}
