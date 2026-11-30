import { useEffect, useState } from "react";
import Analyze from "./Analyze.jsx";
import Benchmark from "./Benchmark.jsx";
import Compress from "./Compress.jsx";
import Home, { Icon } from "./Home.jsx";
import WorkspaceGuide from "./WorkspaceGuide.jsx";
import { API_URL } from "./api.js";
import { PRODUCT_NAME } from "./brand.js";

const pages = [
  { path: "/", label: "Overview" },
  { path: "/analyze", label: "Analyze" },
  { path: "/compress", label: "Compress" },
  { path: "/benchmarks", label: "Benchmarks" },
];

const sample = "Please, kindly summarize the report in order to save time.";
const fallbackLabels = {
  "gpt-4o": "OpenAI GPT-5.x / GPT-4o (o200k_base)",
  "gpt-3.5-4": "OpenAI GPT-3.5 / GPT-4 (cl100k_base)",
  llama: "TinyLlama 1.1B",
};

function currentPath() {
  const path = window.location.pathname.replace(/\/$/, "") || "/";
  return path === "/benchmark" ? "/benchmarks" : path;
}

function Brand() {
  return (
    <>
      <img className="brand-mark" src="/mark.svg" alt="" width="37" height="37" />
      <span>{PRODUCT_NAME}</span>
    </>
  );
}

export default function App() {
  const [path, setPath] = useState(currentPath);
  const [visited, setVisited] = useState(() => [currentPath()]);
  const [text, setText] = useState(sample);
  const [tokenizerLabels, setTokenizerLabels] = useState(fallbackLabels);
  const page = pages.find((entry) => entry.path === path) || pages[0];

  useEffect(() => {
    const onPopState = () => setPath(currentPath());
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  useEffect(() => {
    document.title = page.path === "/"
      ? `${PRODUCT_NAME} | Less prompt. More signal.`
      : `${page.label} | ${PRODUCT_NAME}`;
    setVisited((previous) => previous.includes(page.path) ? previous : [...previous, page.path]);
  }, [page]);

  useEffect(() => {
    const controller = new AbortController();
    fetch(`${API_URL}/tokenizers`, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        return response.json();
      })
      .then((body) => {
        setTokenizerLabels(Object.fromEntries(
          body.tokenizers.map((id) => [id, body.details?.[id]?.label || fallbackLabels[id] || id])
        ));
      })
      .catch(() => {});
    return () => controller.abort();
  }, []);

  function navigate(event) {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    const next = event.currentTarget.pathname;
    if (next === path) return;
    window.history.pushState(null, "", next);
    setPath(next);
    window.scrollTo(0, 0);
    document.getElementById("main-content")?.focus({ preventScroll: true });
  }

  return (
    <>
      <a className="skip-content" href="#main-content">Skip to content</a>
      <header className="site-header">
        <div className="site-header-inner">
          <a href="/" className="brand" onClick={navigate} aria-label={`${PRODUCT_NAME} home`}><Brand /></a>
          <nav className="site-nav" aria-label="Main navigation">
            {pages.map((entry) => (
              <a key={entry.path} href={entry.path} onClick={navigate}
                aria-current={page.path === entry.path ? "page" : undefined}>
                {entry.label}
              </a>
            ))}
          </nav>
          <a className="button button-primary header-cta" href="/analyze" onClick={navigate}>
            <Icon name="terminal" size={16} /> Open workspace
          </a>
        </div>
      </header>
      <main id="main-content" className={page.path === "/" ? "home" : "workspace"} tabIndex={-1}>
        {(page.path === "/analyze" || visited.includes("/analyze")) && (
          <div hidden={page.path !== "/analyze"}>
            <Analyze text={text} setText={setText} tokenizerLabels={tokenizerLabels} />
          </div>
        )}
        {page.path === "/compress" && <Compress text={text} setText={setText} tokenizerLabels={tokenizerLabels} sampleText={sample} />}
        {(page.path === "/benchmarks" || visited.includes("/benchmarks")) && (
          <div hidden={page.path !== "/benchmarks"}>
            <Benchmark tokenizerLabels={tokenizerLabels} />
          </div>
        )}
        {page.path === "/" && <Home navigate={navigate} />}
        {(page.path === "/analyze" || page.path === "/compress") && (
          <WorkspaceGuide key={page.path} variant={page.path.slice(1)} />
        )}
      </main>
      <footer className="site-footer">
        <div className="site-footer-inner">
          <a href="/" className="brand" onClick={navigate}><Brand /></a>
          <span className="footer-note">An open-source toolkit for prompt analysis.</span>
          <a href="https://github.com/Aryan-Arora/prompttoken" className="footer-link">
            <Icon name="github" size={17} /> GitHub
          </a>
        </div>
      </footer>
    </>
  );
}
