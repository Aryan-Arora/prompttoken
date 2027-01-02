import { useEffect, useLayoutEffect, useState } from "react";
import { API_URL } from "./api.js";
import { SETUP_COMMAND } from "./brand.js";
import SavingsPreview from "./HomeSavings.jsx";
import Playground from "./Playground.jsx";
import useEntrance from "./useEntrance.js";
import Fold from "./Fold.jsx";
import CopyButton from "./CopyButton.jsx";
import EarlyAccess from "./EarlyAccess.jsx";
import { priceLabel, showsRupees } from "./prices.js";
import AgentSetup from "./AgentSetup.jsx";
import measurements from "./measurements.json";
import "./HomeHero.css";
import "./HomeSections.css";
import "./HomeMotion.css";

const ICONS = {
  check: <path d="m5 12 4 4L19 6" />,
};
export function Icon({ name, size=20 }) { return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{ICONS[name]}</svg>; }

function Hero({ navigate }) {
  return (
    <section className="premium-hero" aria-labelledby="home-heading">
      <div className="hero-inner site-width">
        <div className="premium-hero-copy">
          <h1 id="home-heading">Make your AI limits <span>last longer.</span></h1>
          <p>Fit more into ChatGPT, Claude, Gemini or any other model. Trim logs, prompts and documents before you send them, protect critical instructions and review every edit.</p>
          <a className="button button-primary hero-try" href="/compress" onClick={navigate}>Try it on your text</a>
          <AgentSetup><a href="/compress" onClick={navigate}>Or paste text in the editor</a></AgentSetup>
        </div>
        <Fold />
      </div>
    </section>
  );
}

// Same results as /benchmarks. The logs run from the longest strip to the shortest.
const evidence = [
  {
    name: "Logs", method: "Medium", figure: "1.2–94.2% fewer tokens",
    note: "Repeated lines shrink the most. Every distinct warning and error survived in eight samples.",
    strips: measurements.logs.rows
      .map(({ name, mediumSavedPct }) => ({ name, cut: mediumSavedPct }))
      .sort((a, b) => a.cut - b.cut),
  },
  {
    name: "Written instructions", method: "Light LLMLingua-2", figure: "16.4% fewer tokens",
    note: "The model kept 101% of its original score (95% interval 93–112%), so the test couldn't rule out a loss.",
    cut: 16.4,
  },
  {
    name: "Retrieved passages", method: "Aggressive", figure: "46.2% fewer words",
    note: "The reference answer was still in the text for 92.8% of 2,000 questions. This doesn't measure answer quality.",
    cut: 46.2,
  },
];

function Strip({ cut, order = 0 }) {
  const [strip, phase] = useEntrance();
  return (
    <div className="evidence-strip" ref={strip} data-motion={phase} aria-hidden="true"
      style={{ "--left": `${100 - cut}%`, "--delay": `${order * 45}ms` }}>
      <i />
    </div>
  );
}

function Evidence({ navigate }) {
  return (
    <section className="home-evidence site-width" aria-labelledby="proof-title">
      <h2 id="proof-title">How much you can cut depends on the text.</h2>
      <p>Every strip started at the same length. The paper is what was left to send.</p>
      <div className="evidence-groups">
        {evidence.map(({ name, method, figure, note, strips, cut }) => (
          <article key={name}>
            <h3>{name} <span>{method}</span></h3>
            {strips ? (
              <ul className="evidence-strips">
                {strips.map((strip, index) => (
                  <li key={strip.name}>
                    <Strip cut={strip.cut} order={index} />
                    {strip.name} <strong>−{strip.cut.toFixed(1)}%</strong>
                  </li>
                ))}
              </ul>
            ) : <Strip cut={cut} />}
            <p className="evidence-figure">{figure}</p>
            <p>{note}</p>
          </article>
        ))}
      </div>
      <div className="home-links">
        <a href="/how-toksnip-helps" onClick={navigate}>When it helps, and when not to use it</a>
        <a href="/benchmarks" onClick={navigate}>Compare methods</a>
        <a href="/research#check" onClick={navigate}>Check it on your own files</a>
        <a href="/research" onClick={navigate}>Read the study</a>
      </div>
    </section>
  );
}

const modes = {
  mcp: {
    name: "MCP", label: "Needs uv. Connects Claude Code, Codex and Cursor.",
    snippet: SETUP_COMMAND,
    action: "Set up Claude or Cursor", href: "/mcp",
  },
  api: {
    name: "REST API", label: "Set TOKSNIP_API_KEY before running this command.",
    snippet: `curl https://toksnip.vercel.app/api/v1/compress \\
  -H "Authorization: Bearer $TOKSNIP_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"text":"Please summarize this report in order to explain the outage.","method":"auto"}'`,
    action: "Get API key", href: "/account",
  },
};

function Integrations({ navigate, accounts }) {
  const [mode, setMode] = useState("mcp");
  const current = modes[mode];
  const showSetup = !accounts && mode === "api";
  return (
    <section className="integration-section site-width" aria-labelledby="integration-title">
      <h2 id="integration-title">Use it where you already work.</h2>
      <div className="integration-tabs" role="group" aria-label="Choose integration">
        {Object.entries(modes).map(([id, item]) => (
          <button type="button" key={id} aria-pressed={mode === id} onClick={() => setMode(id)}>{item.name}</button>
        ))}
      </div>
      <div className="integration-code">
        <pre><code>{current.snippet}</code></pre>
        <CopyButton key={mode} text={current.snippet} />
      </div>
      <p>{current.label}</p>
      <div className="home-links">
        <a href={showSetup ? "/start#start-api" : current.href} onClick={navigate}>
          {showSetup ? "API setup" : current.action}
        </a>
        {mode === "mcp" && (
          <a href="https://registry.modelcontextprotocol.io/?q=toksnip">Listed in the official MCP Registry</a>
        )}
        <a href="/claude-code-limit" onClick={navigate}>What uses up a Claude Code limit</a>
      </div>
    </section>
  );
}

// Same defaults as backend/app/billing.py plans(). They are in the page itself so that prices show
// without JavaScript, and are replaced by the live labels when those load.
const PRICES = [
  { name: "Pro", price_label: "$12 a month", price_label_inr: "₹499 a month" },
  { name: "Team", price_label: "$39 a month", price_label_inr: "₹3,000 a month" },
];

const plans = [
  ["Free", "2 million", ["Web compressor and analyzer", "Personal API key", "Local MCP server"]],
  ["Pro", "50 million", ["Everything in Free", "25× the Free allowance", "One account for your apps"]],
  ["Team", "250 million", ["Everything in Pro", "Individual API keys", "Up to 5 seats"]],
];

function Pricing({ navigate, accounts, signedIn }) {
  const [plan, setPlan] = useState("Pro");
  const [prices, setPrices] = useState(PRICES);
  const [rupees, setRupees] = useState(false); // the prerendered page is the same for every country
  // Checkout is open, so the page sells both plans from the start, also when the request below is slow or
  // fails. A reply without a plan, as when checkout is closed, brings back "Coming soon" and the form.
  const [onSale, setOnSale] = useState(["Pro", "Team"]);
  const open = accounts ? onSale : []; // buying needs an account

  useLayoutEffect(() => setRupees(showsRupees()), []);

  useEffect(() => {
    const controller = new AbortController();
    fetch(`${API_URL}/billing/plans`, { signal: controller.signal })
      .then((response) => (response.ok ? response.json() : null))
      .then((body) => {
        if (!Array.isArray(body?.plans)) return;
        setPrices(body.plans);
        setRupees(showsRupees(body.country));
        setOnSale(body.plans.filter((p) => Object.values(body.currencies ?? {}).some((ids) => ids.includes(p.id))).map((p) => p.name));
      })
      .catch(() => {}); // keep the printed prices and buttons
    return () => controller.abort();
  }, []);

  function price(name) {
    const found = name !== "Free" && prices.find((p) => p.name === name);
    return found ? priceLabel(found, rupees) : rupees ? "₹0" : "$0";
  }

  function askFor(event, name) {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    setPlan(name);
    requestAnimationFrame(() => document.getElementById("early-access-email")?.focus({ preventScroll: true }));
  }

  return (
    <section className="pricing-section site-width" id="pricing" tabIndex={-1} aria-labelledby="pricing-title">
      <div className="pricing-heading">
        <h2 id="pricing-title">2 million API tokens free every month.</h2>
        <p>Use the web app without an account. Create a key when you’re ready to connect your code.</p>
      </div>
      <div className="pricing-plans">
        {plans.map(([name, amount, features]) => {
          const label = price(name);
          const amountLabel = label.replace(/ a month$/, "");
          return (
            <article key={name}>
              <h3>{name}{name !== "Free" && !open.includes(name) && <span className="pricing-soon">Coming soon</span>}</h3>
              <p className="pricing-price">
                <strong>{amountLabel}</strong>
                {label.slice(amountLabel.length)}
              </p>
              <p>{amount} API input tokens per month</p>
              <ul>{features.map(feature => <li key={feature}><Icon name="check" size={15}/>{feature}</li>)}</ul>
              {name === "Free"
                ? <a className="button button-primary" href={!accounts ? "/compress?example=logs" : signedIn ? "/account" : "/account?mode=signup"} onClick={navigate}>{signedIn ? "Dashboard" : "Start free"}</a>
                : open.includes(name)
                ? <a className="button button-secondary" href={`/account?plan=${name.toLowerCase()}${signedIn ? "" : "&mode=signup"}`} onClick={navigate}>Choose {name}</a>
                : <a className="button button-secondary" href="#early-access" onClick={(event) => askFor(event, name)}>Get early access</a>}
            </article>
          );
        })}
      </div>
      <p className="pricing-note">
        Your billing country sets the price at checkout.{" "}
        <button type="button" onClick={() => setRupees(!rupees)}>{rupees ? "Billed outside India?" : "Billed in India?"}</button>
      </p>
      {plans.slice(1).some(([name]) => !open.includes(name)) && <EarlyAccess plan={plan} setPlan={setPlan} />}
    </section>
  );
}

export default function Home({ navigate, accounts, signedIn, openDraft }) {
  const [draft, setDraft] = useState({ text: "", result: null });
  const [sampleId, setSampleId] = useState("logs");

  useLayoutEffect(() => {
    // The browser may resolve the fragment before React mounts these sections.
    const section = window.location.hash.slice(1);
    if (["playground", "savings", "pricing", "early-access"].includes(section)) {
      document.getElementById(section)?.scrollIntoView({ block: "start" });
    }
  }, []);

  return (
    <div className="premium-home">
      <Hero navigate={navigate} />
      <Playground sampleId={sampleId} select={setSampleId} draft={draft} setDraft={setDraft}
        navigate={navigate} openDraft={openDraft} />
      <SavingsPreview navigate={navigate} result={draft.result} sampleId={sampleId} />
      <Evidence navigate={navigate} />
      <Integrations navigate={navigate} accounts={accounts} />
      <Pricing navigate={navigate} accounts={accounts} signedIn={signedIn} />
    </div>
  );
}
