import { useEffect, useState } from "react";
import Account from "./Account.jsx";
import Analyze from "./Analyze.jsx";
import Benchmark from "./Benchmark.jsx";
import Compress from "./Compress.jsx";
import DesktopHome from "./DesktopHome.jsx";
import Home from "./Home.jsx";
import InfoPages, { infoPages } from "./InfoPages.jsx";
import SiteFooter from "./SiteFooter.jsx";
import WorkspaceGuide from "./WorkspaceGuide.jsx";
import { API_URL, DESKTOP_BUILD } from "./api.js";
import { PRODUCT_NAME } from "./brand.js";
import { useAuth } from "./AuthContext.jsx";

const pages = [
  { path: "/", label: DESKTOP_BUILD ? "Start" : "Overview" },
  { path: "/analyze", label: "Analyze" },
  { path: "/compress", label: "Compress" },
  { path: "/benchmarks", label: "Benchmarks" },
];
const workspacePaths = ["/analyze", "/compress", "/benchmarks"];
const notFound = { path: "/404", label: "Page not found" };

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
      <img className="brand-mark" src="/mark.svg" alt="" width="34" height="34" />
      <span>{PRODUCT_NAME}</span>
    </>
  );
}

export default function App() {
  const { configured: authConfigured, loading: authLoading, user } = useAuth();
  const [path, setPath] = useState(currentPath);
  const [visited, setVisited] = useState(() => [currentPath()]);
  const [text, setText] = useState(sample);
  const [tokenizerLabels, setTokenizerLabels] = useState(fallbackLabels);
  const [catalogError, setCatalogError] = useState(false);
  const [catalogAttempt, setCatalogAttempt] = useState(0);
  const infoPage = infoPages.find((entry) => entry.path === path);
  const accountPage = path === "/account" ? { path: "/account", label: "Account" } : null;
  const page = pages.find((entry) => entry.path === path) || infoPage || accountPage || notFound;
  const isHome = page.path === "/";
  const isWorkspace = workspacePaths.includes(page.path);
  const needsCatalog = isWorkspace || visited.some((entry) => workspacePaths.includes(entry));

  useEffect(() => {
    const onPopState = () => setPath(currentPath());
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  useEffect(() => {
    document.title = page.path === "/" && !DESKTOP_BUILD
      ? `${PRODUCT_NAME} | Prompt analysis and compression`
      : `${page.label} | ${PRODUCT_NAME}`;
    if (isWorkspace) {
      setVisited((previous) => previous.includes(page.path) ? previous : [...previous, page.path]);
    }
  }, [isWorkspace, page]);

  useEffect(() => {
    if (!needsCatalog) return;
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
      .catch(() => {
        if (!controller.signal.aborted) setCatalogError(true);
      });
    return () => controller.abort();
  }, [catalogAttempt, needsCatalog]);

  function retryCatalog() {
    setCatalogError(false);
    setCatalogAttempt((attempt) => attempt + 1);
  }

  function navigate(event) {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    const next = event.currentTarget.pathname;
    const destination = `${next}${event.currentTarget.search}${event.currentTarget.hash}`;
    if (next === path && !event.currentTarget.hash) return;
    window.history.pushState(null, "", destination);
    setPath(next);
    if (event.currentTarget.hash) {
      requestAnimationFrame(() => document.querySelector(event.currentTarget.hash)?.scrollIntoView());
    } else {
      window.scrollTo(0, 0);
    }
    document.getElementById("main-content")?.focus({ preventScroll: true });
  }

  return (
    <>
      <a className="skip-content" href="#main-content">Skip to content</a>
      <header className={DESKTOP_BUILD ? "site-header desktop-site-header" : "site-header"}>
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
          {!DESKTOP_BUILD && authConfigured && (
            <a className="header-account" href="/account" onClick={navigate} aria-current={page.path === "/account" ? "page" : undefined}>
              <span className="header-account-dot" aria-hidden="true" />
              {authLoading ? "Account" : user ? (user.name?.split(" ")[0] || "Account") : "Sign in"}
            </a>
          )}
          {!DESKTOP_BUILD && !authConfigured && isHome && (
            <a className="button button-primary header-cta" href="/analyze" onClick={navigate}>
              Open workspace
            </a>
          )}
        </div>
      </header>
      <main id="main-content" className={isHome ? (DESKTOP_BUILD ? "desktop-home" : "home") : "workspace"} tabIndex={-1}>
        {isWorkspace && catalogError && (
          <div className="workspace-notice">
            <p role="status">The tokenizer list couldn’t load. Check the local API connection.</p>
            <button className="button button-secondary" type="button" onClick={retryCatalog}>Retry</button>
          </div>
        )}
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
        {isHome && (DESKTOP_BUILD ? <DesktopHome navigate={navigate} /> : <Home navigate={navigate} />)}
        {infoPage && <InfoPages path={infoPage.path} navigate={navigate} />}
        {accountPage && <Account navigate={navigate} restoreText={setText} />}
        {(page.path === "/analyze" || page.path === "/compress") && (
          <WorkspaceGuide key={page.path} variant={page.path.slice(1)} />
        )}
        {page === notFound && (
          <section className="workspace-intro">
            <h1>Page not found</h1>
            <p>Check the address or <a className="workspace-guide-link" href="/" onClick={navigate}>return to Toksnip</a>.</p>
          </section>
        )}
      </main>
      <SiteFooter brand={<Brand />} desktop={DESKTOP_BUILD} navigate={navigate} path={page.path} />
    </>
  );
}
