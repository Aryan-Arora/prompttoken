import { lazy, Suspense, useEffect, useState } from "react";
import PageHead from "./PageHead.jsx";
import Home from "./Home.jsx";
import SiteFooter from "./SiteFooter.jsx";
import { API_URL, DESKTOP_BUILD } from "./api.js";
import { PRODUCT_NAME } from "./brand.js";
import { LOG_EXAMPLE, STARTER_TEXT } from "./examples.js";
import { useAuth } from "./AuthContext.jsx";
import { initials } from "./initials.js";

const Account = lazy(() => import("./Account.jsx"));
const Analyze = lazy(() => import("./Analyze.jsx"));
const Benchmark = lazy(() => import("./Benchmark.jsx"));
const Compress = lazy(() => import("./Compress.jsx"));
const DesktopStats = lazy(() => import("./DesktopStats.jsx"));
const Feedback = lazy(() => import("./Feedback.jsx"));
const InfoPages = lazy(() => import("./InfoPages.jsx"));
const Owner = lazy(() => import("./Owner.jsx"));
const Profile = lazy(() => import("./Profile.jsx"));
const WorkspaceGuide = lazy(() => import("./WorkspaceGuide.jsx"));
if (DESKTOP_BUILD) import("./Desktop.css");

const infoPages = [
  { path: "/mcp", label: "MCP setup" }, { path: "/log-compressor", label: "Log compressor" },
  { path: "/connect-logs", label: "Connect Loki or Datadog" },
  { path: "/research", label: "Research" }, { path: "/claude-code-limit", label: "Claude Code limit" },
  { path: "/claude-code-compact", label: "Claude Code /compact" }, { path: "/claude-code-codex-tokens", label: "Claude Code vs Codex tokens" },
  { path: "/prompt-is-too-long", label: "Prompt is too long" },
  { path: "/prompt-compression", label: "Prompt compression" }, { path: "/rtk-vs-headroom", label: "RTK vs Headroom" },
  { path: "/llmlingua-vs-toksnip", label: "LLMLingua vs Toksnip" }, { path: "/grep-vs-log-compression", label: "grep vs log compression" },
  { path: "/prompt-caching-vs-compression", label: "Caching vs compression" }, { path: "/how-toksnip-helps", label: "What Toksnip helps with" },
  { path: "/start", label: "Get started" }, { path: "/docs", label: "Documentation" },
  { path: "/support", label: "Support" }, { path: "/privacy", label: "Privacy" },
  { path: "/terms", label: "Terms" }, { path: "/refunds", label: "Cancellation and refunds" },
  { path: "/shipping", label: "Shipping and delivery" }, { path: "/contact", label: "Contact" },
  { path: "/security", label: "Security" },
];

const pages = DESKTOP_BUILD ? [
  { path: "/", label: "Stats" },
  { path: "/compress", label: "Compress" },
  { path: "/analyze", label: "Analyze" },
  { path: "/activity", label: "Activity" },
  { path: "/benchmarks", label: "Benchmarks" },
  { path: "/plan", label: "Plan" },
  { path: "/settings", label: "Settings" },
] : [
  { path: "/", label: "Overview" },
  { path: "/analyze", label: "Analyze" },
  { path: "/compress", label: "Compress" },
  { path: "/benchmarks", label: "Benchmarks" },
  { path: "/mcp", label: "MCP" },
];
const desktopPaths = DESKTOP_BUILD ? ["/", "/activity", "/plan", "/settings"] : [];
const navigation = DESKTOP_BUILD ? pages : pages.filter(({ path }) => path !== "/");
const workspacePaths = ["/analyze", "/compress", "/benchmarks"];
const notFound = { path: "/404", label: "Page not found" };

const fallbackLabels = {
  "gpt-4o": "OpenAI GPT-5.x / GPT-4o (o200k_base)",
  "openai-harmony": "OpenAI gpt-oss (o200k_harmony)",
  "gpt-3.5-4": "OpenAI GPT-3.5 / GPT-4 (cl100k_base)",
  llama: "Llama-style comparison (TinyLlama 1.1B)",
  qwen3: "Qwen 3 (Qwen3-0.6B tokenizer)",
  "mistral-v3": "Mistral v3 (Mistral-7B-Instruct-v0.3)",
  bert: "BERT base uncased (WordPiece)",
  gpt2: "GPT-2 legacy tokenizer",
};

function currentPath() {
  const path = window.location.pathname.replace(/^\/index\.html$/, "/").replace(/\.html$|\/$/, "") || "/";
  return path === "/benchmark" ? "/benchmarks" : path;
}

// The sign-in form opens differently for "Start free", "Choose Pro" and "Sign in", which share one page.
function accountRequest() {
  const query = new URLSearchParams(typeof window === "undefined" ? "" : window.location.search);
  return `${query.get("mode") || ""}|${query.get("plan") || ""}`;
}

function Brand() {
  return (
    <>
      <img className="brand-mark" src="/mark.svg" alt="" width="34" height="34" />
      <span>{PRODUCT_NAME}</span>
    </>
  );
}

// This effect commits with the initial route, including any lazy workspace.
function InitialRouteReady() {
  useEffect(() => {
    document.dispatchEvent(new Event("toksnip:ready"));
  }, []);
  return null;
}

export default function App({ initialPath }) {
  const { configured: authConfigured, loading: authLoading, user } = useAuth();
  const [path, setPath] = useState(() => initialPath ?? currentPath());
  const [visited, setVisited] = useState(() => [path]);
  const [text, setDraftText] = useState(() => path === "/compress" ? LOG_EXAMPLE : STARTER_TEXT);
  const [accountKey, setAccountKey] = useState(accountRequest);
  const [spans, setSpans] = useState([]);
  const [tokenizerLabels, setTokenizerLabels] = useState(fallbackLabels);
  const [catalogError, setCatalogError] = useState(false);
  const [catalogAttempt, setCatalogAttempt] = useState(0);
  const [menuOpen, setMenuOpen] = useState(false);
  const infoPage = infoPages.find((entry) => entry.path === path);
  const accountPage = path === "/account" ? { path: "/account", label: "Account" } : null;
  const profilePage = path === "/profile" ? { path: "/profile", label: "Profile" } : null;
  const ownerPage = path === "/owner" && !DESKTOP_BUILD ? { path: "/owner", label: "Owner" } : null;
  const page = pages.find((entry) => entry.path === path) || infoPage || accountPage || profilePage || ownerPage || notFound;
  const isHome = page.path === "/";
  const isWorkspace = workspacePaths.includes(page.path);
  const needsCatalog = isWorkspace || visited.some((entry) => workspacePaths.includes(entry));

  useEffect(() => {
    const onPopState = () => { setPath(currentPath()); setAccountKey(accountRequest()); };
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  useEffect(() => setMenuOpen(false), [path]);

  useEffect(() => {
    if (!menuOpen) return;
    const outside = (event) => {
      if (!event.target.closest(".site-header-inner")) setMenuOpen(false);
    };
    const mobile = window.matchMedia("(max-width: 760px)");
    const closeMenu = () => setMenuOpen(false);
    mobile.addEventListener("change", closeMenu);
    document.addEventListener("pointerdown", outside);
    return () => {
      mobile.removeEventListener("change", closeMenu);
      document.removeEventListener("pointerdown", outside);
    };
  }, [menuOpen]);

  useEffect(() => {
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

  // Protection belongs to the shared draft, even while Compress is unmounted.
  // Offsets stop being valid as soon as either editor replaces the text.
  function setText(value) {
    if (value !== text) setSpans([]);
    setDraftText(value);
  }

  function retryCatalog() {
    setCatalogError(false);
    setCatalogAttempt((attempt) => attempt + 1);
  }

  function navigate(event) {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    openPage(event.currentTarget);
  }

  function openPage({ pathname: next, search = "", hash = "" }) {
    const destination = `${next}${search}${hash}`;
    if (next === path && !hash && !window.location.hash && (next !== "/account" || search === window.location.search)) {
      setMenuOpen(false);
      window.scrollTo(0, 0);
      return;
    }
    const anchor = hash.slice(1);
    window.history.pushState(null, "", destination);
    setPath(next);
    setAccountKey(accountRequest());
    setMenuOpen(false);
    if (anchor) {
      requestAnimationFrame(() => {
        const target = document.getElementById(anchor);
        target?.scrollIntoView();
        if (anchor === "pricing") target?.focus({ preventScroll: true });
      });
    } else {
      window.scrollTo(0, 0);
    }
    document.getElementById("main-content")?.focus({ preventScroll: true });
  }

  return (
    <>
      {DESKTOP_BUILD ? <title>{page.label} | {PRODUCT_NAME}</title> : <PageHead path={page.path} />}
      <a className="skip-content" href="#main-content">Skip to content</a>
      <header className={DESKTOP_BUILD ? "site-header desktop-site-header" : "site-header"}>
        <div className="site-header-inner" onKeyDown={(event) => {
          if (menuOpen && event.key === "Escape") {
            setMenuOpen(false);
            event.currentTarget.querySelector(".site-menu-toggle")?.focus();
          }
        }} onBlur={(event) => {
          if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget)) setMenuOpen(false);
        }}>
          <a href="/" className="brand" onClick={navigate} aria-label={`${PRODUCT_NAME} home`}><Brand /></a>
          {!DESKTOP_BUILD && (
            <button className="site-menu-toggle" type="button" aria-expanded={menuOpen}
              aria-controls="main-navigation" aria-label={menuOpen ? "Close navigation" : "Open navigation"}
              onClick={() => setMenuOpen((open) => !open)}>
              <span /><span />
            </button>
          )}
          <nav id="main-navigation" className={`site-nav${menuOpen ? " is-open" : ""}`} aria-label="Main navigation">
            {navigation.map((entry) => (
              <a key={entry.path} href={entry.path} onClick={navigate}
                aria-current={page.path === entry.path ? "page" : undefined}>
                {entry.label}
              </a>
            ))}
            {!DESKTOP_BUILD && <a href="/#pricing" onClick={navigate}>Pricing</a>}
            {!DESKTOP_BUILD && authConfigured && !authLoading && !user && <a className="nav-signin" href="/account" onClick={navigate}>Sign in</a>}
          </nav>
          {!DESKTOP_BUILD && authConfigured && (
            <div className="header-user">
              {!authLoading && !user && <a className="header-signin" href="/account" onClick={navigate}>Sign in</a>}
              <a className={user ? "header-account" : "button button-primary header-cta"} href={user || authLoading ? "/account" : "/account?mode=signup"} onClick={navigate} aria-current={page.path === "/account" ? "page" : undefined}>
                {user && <span className="header-account-dot" aria-hidden="true" />}
                {authLoading ? "Account" : user ? "Dashboard" : "Start free"}
              </a>
              {user && (
                <a className="header-profile" href="/profile" onClick={navigate} aria-label="Your profile" title="Your profile"
                  aria-current={page.path === "/profile" ? "page" : undefined}>
                  <span aria-hidden="true">{initials(user)}</span>
                </a>
              )}
            </div>
          )}
          {!DESKTOP_BUILD && !authConfigured && (
            <a className="button button-primary header-cta" href={isHome ? "/compress?example=prompt" : "/start"} onClick={navigate}>
              {isHome ? "Start free" : "Get started"}
            </a>
          )}
        </div>
      </header>
      <main id="main-content" className={isHome && !DESKTOP_BUILD ? "home" : "workspace"} tabIndex={-1}>
        {isWorkspace && catalogError && (
          <div className="workspace-notice">
            <p role="status">The tokenizer list couldn’t load. You can still try the built-in list.</p>
            <button className="button button-secondary" type="button" onClick={retryCatalog}>Retry</button>
          </div>
        )}
        <Suspense fallback={<div className="route-loading" role="status"><span />Loading workspace…</div>}>
        {(page.path === "/analyze" || visited.includes("/analyze")) && (
          <div hidden={page.path !== "/analyze"}>
            <Analyze text={text} setText={setText} tokenizerLabels={tokenizerLabels} />
          </div>
        )}
        {page.path === "/compress" && (
          <Compress text={text} setText={setText} spans={spans} setSpans={setSpans}
            tokenizerLabels={tokenizerLabels} navigate={navigate} />
        )}
        {(page.path === "/benchmarks" || visited.includes("/benchmarks")) && (
          <div hidden={page.path !== "/benchmarks"}>
            <Benchmark tokenizerLabels={tokenizerLabels} />
          </div>
        )}
        {desktopPaths.includes(page.path) && <DesktopStats key={page.path} path={page.path} navigate={navigate} />}
        {isHome && !DESKTOP_BUILD && (
          <Home navigate={navigate} accounts={authConfigured} signedIn={Boolean(user)}
            openDraft={(draft) => {
              setText(draft);
              openPage({ pathname: "/compress" });
            }}
          />
        )}
        {infoPage && <InfoPages path={infoPage.path} navigate={navigate} />}
        {accountPage && <Account key={accountKey} navigate={navigate} restoreText={setText} />}
        {profilePage && <Profile navigate={navigate} restoreText={setText} />}
        {ownerPage && <Owner navigate={navigate} />}
        {(page.path === "/analyze" || page.path === "/compress") && (
          <WorkspaceGuide key={page.path} variant={page.path.slice(1)} />
        )}
        {page === notFound && (
          <section className="workspace-intro missing-page">
            <h1>Page not found</h1>
            <p>Nothing lives at this address. It may have moved, or the link has a typo.</p>
            <a className="button button-primary" href="/" onClick={navigate}>Go to the home page</a>
            <ul>
              <li><a href="/compress" onClick={navigate}>Compress a prompt or log</a></li>
              <li><a href="/analyze" onClick={navigate}>Count tokens</a></li>
              {!DESKTOP_BUILD && <li><a href="/#pricing" onClick={navigate}>See pricing</a></li>}
              {!DESKTOP_BUILD && <li><a href="/start" onClick={navigate}>Get started</a></li>}
            </ul>
          </section>
        )}
        {!DESKTOP_BUILD && <InitialRouteReady />}
        </Suspense>
      </main>
      <SiteFooter brand={<Brand />} desktop={DESKTOP_BUILD} navigate={navigate} path={page.path}
        feedback={<Suspense fallback={null}><Feedback path={page.path} /></Suspense>} />
    </>
  );
}
