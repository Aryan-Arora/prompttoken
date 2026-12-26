import { track } from "./analytics.js";
import { ApiKeysPanel, AuditPanel, PlanPanel, SavingsPanel, TeamPanel } from "./AccountUsage.jsx";
import { useEffect, useState } from "react";
import { useAuth } from "./AuthContext.jsx";
import { clearResetLink, resetLink } from "./resetLink.js";
import SharedComputers from "./SharedComputers.jsx";
import WeekSavings from "./WeekSavings.jsx";
import ToolIntro from "./ToolIntro.jsx";
import "./Account.css";

const EXPIRED = "That reset link has expired or was already used. Enter your email to get a new one.";
const HEADINGS = {
  signin: ["Your saved workspace", "Welcome back"],
  signup: ["Private by default", "Create your workspace"],
  forgot: ["Password reset", "Get a reset link"],
  reset: ["Password reset", "Choose a new password"],
};
const ACTIONS = { signin: "Sign in", signup: "Create account", forgot: "Email me a link", reset: "Change password" };

function AuthForm({ navigate, link, onLinkUsed }) {
  const { configured, signIn, signUp, requestReset, resetPassword } = useAuth();
  const [mode, setMode] = useState(!link ? "signin" : link.token ? "reset" : "forgot");
  const [notice, setNotice] = useState("");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(link && !link.token ? EXPIRED : "");
  const [busy, setBusy] = useState(false);

  function chooseMode(nextMode) {
    setMode(nextMode);
    setPassword("");
    setNotice("");
    setError("");
    onLinkUsed();
  }

  if (!configured) {
    return (
      <div className="panel account-empty">
        <h2>Try Toksnip without signing in</h2>
        <p>Accounts are unavailable on this installation. You can still use both tools.</p>
        <div>
          <a className="button button-primary" href="/compress?example=logs" onClick={navigate}>Try a log</a>
          <a className="button button-secondary" href="/analyze" onClick={navigate}>Analyze text</a>
        </div>
      </div>
    );
  }

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      if (mode === "forgot") {
        await requestReset(email.trim());
        setNotice("If an account uses that email, a reset link is on its way. It works for one hour. Check your spam folder too.");
        return;
      }
      if (mode === "reset") {
        await resetPassword(link.token, password);
        chooseMode("signin");
        setNotice("Your password is changed. Sign in with the new one.");
        return;
      }
      track("sign_in_started");
      if (mode === "signup") await signUp(name.trim(), email.trim(), password);
      else await signIn(email.trim(), password);
    } catch (issue) {
      if (mode === "reset" && ["INVALID_TOKEN", "bad_jwt"].includes(issue.code)) {
        chooseMode("forgot");
        setError(EXPIRED);
      } else setError(issue.message);
    } finally {
      setBusy(false);
    }
  }

  const tab = mode === "signup" ? "signup" : "signin";
  return (
    <div className="account-auth-layout">
      <aside className="account-value" aria-label="Why create an account">
        <span className="account-kicker">Optional workspace</span>
        <h2>See what you save.</h2>
        <p>Start with 2 million API input tokens every month for free.</p>
        <ul>
          <li><strong>Usage and savings</strong><span>Track token counts and estimated savings.</span></li>
          <li><strong>Personal API keys</strong><span>Connect your app and revoke access at any time.</span></li>
          <li><strong>Saved work</strong><span>Reopen or delete the results you choose to save.</span></li>
        </ul>
        <div className="account-continue">
          <span>Continue without an account</span>
          <a href="/analyze" onClick={navigate}>Open Analyze</a>
          <a href="/compress" onClick={navigate}>Open Compress</a>
        </div>
      </aside>
      <section className="panel account-auth" aria-labelledby="account-auth-title">
        <div className="account-mode" role="group" aria-label="Account action">
          <button type="button" id="signin-tab" aria-controls="account-auth-panel" aria-pressed={tab === "signin"} onClick={() => chooseMode("signin")}>Sign in</button>
          <button type="button" id="signup-tab" aria-controls="account-auth-panel" aria-pressed={tab === "signup"} onClick={() => chooseMode("signup")}>Create account</button>
        </div>
        <form id="account-auth-panel" aria-labelledby="account-auth-title" onSubmit={submit}>
          <div className="account-form-heading">
            <span>{HEADINGS[mode][0]}</span>
            <h2 id="account-auth-title">{HEADINGS[mode][1]}</h2>
            {mode === "forgot" ? <p>Enter the email you signed up with.</p>
              : tab === mode && <p>Your prompts remain unsaved until you choose <strong>Save to account</strong>.</p>}
          </div>
          {mode === "signup" && <label>Display name<input value={name} onChange={(event) => setName(event.target.value)} required autoComplete="name" /></label>}
          {mode !== "reset" && <label>Email<input type="email" value={email} onChange={(event) => setEmail(event.target.value)} required autoComplete="email" /></label>}
          {mode !== "forgot" && <label>{mode === "reset" ? "New password" : "Password"}<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} required minLength={8} autoComplete={mode === "signin" ? "current-password" : "new-password"} /><small>At least 8 characters.</small></label>}
          {notice && <p className="account-notice" role="status">{notice}</p>}
          {error && <p className="account-error" role="alert">{error}</p>}
          <button className="button button-primary" type="submit" disabled={busy}>{busy ? "Working…" : ACTIONS[mode]}</button>
          {mode === "signin" && <button className="account-text-button" type="button" onClick={() => chooseMode("forgot")}>Forgot your password?</button>}
          {tab !== mode && <button className="account-text-button" type="button" onClick={() => chooseMode("signin")}>Back to sign in</button>}
          <p className="account-privacy-note">Account authentication is provided by Neon. Read the <a href="/privacy" onClick={navigate}>privacy notice</a>.</p>
        </form>
      </section>
    </div>
  );
}

function SavedWorkspace({ navigate, restoreText }) {
  const { user, signOut, deleteAccount, apiFetch } = useAuth();
  const [runs, setRuns] = useState([]);
  const [owner, setOwner] = useState(false);
  const [nextCursor, setNextCursor] = useState(null);
  const [status, setStatus] = useState("Loading saved work…");
  const [confirmDelete, setConfirmDelete] = useState("");
  const [opening, setOpening] = useState("");
  const [showAccountDelete, setShowAccountDelete] = useState(false);
  const [deletePhrase, setDeletePhrase] = useState("");
  const [deletePassword, setDeletePassword] = useState("");
  const [accountDeleteError, setAccountDeleteError] = useState("");
  const [deletingAccount, setDeletingAccount] = useState(false);

  useEffect(() => {
    let active = true;
    // Only decides whether to show the link: the server checks again before it sends any numbers.
    apiFetch("/account").then((response) => response.ok ? response.json() : null)
      .then((body) => { if (active) setOwner(body?.owner === true); }).catch(() => {});
    return () => { active = false; };
  }, [apiFetch]);

  useEffect(() => {
    let active = true;
    apiFetch("/account/runs")
      .then(async (response) => {
        if (!response.ok) throw new Error((await response.json().catch(() => ({}))).detail || "Could not load saved work.");
        return response.json();
      })
      .then((body) => { if (active) { setRuns(body.runs); setNextCursor(body.next_cursor); setStatus(""); } })
      .catch((error) => { if (active) setStatus(error.message); });
    return () => { active = false; };
  }, [apiFetch]);

  async function remove(id) {
    const response = await apiFetch(`/account/runs/${id}`, { method: "DELETE" });
    if (response.ok) {
      setRuns((previous) => previous.filter((run) => run.id !== id));
      setConfirmDelete("");
    }
    else setStatus("Could not delete that saved item.");
  }

  async function loadMore() {
    setStatus("Loading more saved work…");
    const response = await apiFetch(`/account/runs?cursor=${encodeURIComponent(nextCursor)}`);
    if (!response.ok) {
      setStatus("Could not load more saved work.");
      return;
    }
    const body = await response.json();
    setRuns((previous) => [...previous, ...body.runs]);
    setNextCursor(body.next_cursor);
    setStatus("");
  }

  async function reopen(event, run) {
    event.preventDefault();
    const destination = event.currentTarget.getAttribute("href");
    setOpening(run.id);
    setStatus("");
    const response = await apiFetch(`/account/runs/${run.id}`);
    if (!response.ok) {
      setOpening("");
      setStatus("Could not open that saved item.");
      return;
    }
    const detail = await response.json();
    restoreText(detail.original_text);
    window.history.pushState(null, "", destination);
    window.dispatchEvent(new PopStateEvent("popstate"));
    window.scrollTo(0, 0);
  }

  async function removeAccount(event) {
    event.preventDefault();
    setDeletingAccount(true);
    setAccountDeleteError("");
    try {
      await deleteAccount(deletePassword);
      restoreText("");
      window.history.pushState(null, "", "/");
      window.dispatchEvent(new PopStateEvent("popstate"));
      window.scrollTo(0, 0);
    } catch (issue) {
      setAccountDeleteError(issue.message);
    } finally {
      setDeletingAccount(false);
    }
  }

  return (
    <div className="account-workspace">
      <section className="panel account-profile">
        <div><span>Signed in as</span><strong>{user.name || user.email}</strong><small>{user.name && user.email}</small></div>
        <button className="button button-secondary" type="button" onClick={signOut}>Sign out</button>
      </section>
      <nav className="account-shortcuts" aria-label="Dashboard sections">
        <a href="#week-title">This week</a>
        <a href="#savings-title">Savings</a>
        <a href="#computers-title">Your computers</a>
        <a href="#keys-title">API keys</a>
        <a href="#plan-title">Plan</a>
        <a href="#audit-title">Audit log</a>
        <a href="#saved-work-title">Saved work</a>
        {owner && <a href="/owner" onClick={navigate}>Everyone's savings</a>}
      </nav>
      <WeekSavings navigate={navigate} />
      <SavingsPanel navigate={navigate} />
      <SharedComputers />
      <ApiKeysPanel />
      <PlanPanel />
      <TeamPanel />
      <AuditPanel />
      <section className="account-saved" aria-labelledby="saved-work-title">
        <div className="account-saved-heading"><div><h2 id="saved-work-title">Saved work</h2><p>Only results you explicitly save appear here.</p></div><span>{runs.length}{nextCursor ? "+" : ""} loaded</span></div>
        {status && <p className="account-status" role="status">{status}</p>}
        {!status && runs.length === 0 && <div className="panel account-empty"><span className="account-empty-mark" aria-hidden="true">+</span><h3>No saved results yet</h3><p>Run Analyze or Compress, then choose Save to account.</p><div><a className="button button-secondary" href="/analyze" onClick={navigate}>Open Analyze</a><a className="button button-secondary" href="/compress" onClick={navigate}>Open Compress</a></div></div>}
        <div className="account-run-grid">
          {runs.map((run) => (
            <article className="panel account-run" key={run.id}>
              <div><span className="account-kind">{run.kind}</span><time dateTime={run.created_at}>{new Date(run.created_at).toLocaleString()}</time></div>
              <h3>{run.title}</h3>
              <p>Prompt content stays unloaded until you choose to open this saved item.</p>
              <div className="account-run-actions">
                <a className="button button-secondary" href={run.kind === "analysis" ? "/analyze" : "/compress"} onClick={(event) => reopen(event, run)}>{opening === run.id ? "Opening…" : "Open prompt"}</a>
                {confirmDelete === run.id ? (
                  <span className="account-delete-confirm">
                    <button type="button" onClick={() => remove(run.id)}>Delete now</button>
                    <button type="button" onClick={() => setConfirmDelete("")}>Cancel</button>
                  </span>
                ) : <button type="button" onClick={() => setConfirmDelete(run.id)}>Delete</button>}
              </div>
            </article>
          ))}
        </div>
        {nextCursor && !status && <button className="button button-secondary" type="button" onClick={loadMore}>Load more</button>}
      </section>
      <section className="panel account-danger" aria-labelledby="delete-account-title">
        <div>
          <span>Account controls</span>
          <h2 id="delete-account-title">Delete account</h2>
          <p>This permanently deletes every saved prompt and result, your usage counts, API keys and any savings shared from connected computers, then removes your Neon sign-in identity. This cannot be undone.</p>
        </div>
        {!showAccountDelete ? (
          <button className="button account-danger-button" type="button" onClick={() => setShowAccountDelete(true)}>Delete account…</button>
        ) : (
          <form className="account-danger-form" onSubmit={removeAccount}>
            <label>Type <strong>DELETE</strong> to confirm<input value={deletePhrase} onChange={(event) => setDeletePhrase(event.target.value)} autoComplete="off" required /></label>
            <label>Current password<input type="password" value={deletePassword} onChange={(event) => setDeletePassword(event.target.value)} autoComplete="current-password" required /></label>
            {accountDeleteError && <p className="account-error" role="alert">{accountDeleteError}</p>}
            <div>
              <button className="button account-danger-button" type="submit" disabled={deletePhrase !== "DELETE" || !deletePassword || deletingAccount}>{deletingAccount ? "Deleting…" : "Permanently delete account"}</button>
              <button className="button button-secondary" type="button" disabled={deletingAccount} onClick={() => { setShowAccountDelete(false); setDeletePhrase(""); setDeletePassword(""); setAccountDeleteError(""); }}>Cancel</button>
            </div>
          </form>
        )}
      </section>
    </div>
  );
}

// The Mac app opens /account?connect=mac&state=…&name=… in the browser. Connect makes an ordinary API key
// for that Mac and hands it to the app at toksnip://, an address macOS gives only to the app that asked.
function connectRequest() {
  const query = new URLSearchParams(window.location.search);
  const state = query.get("state") || "";
  if (query.get("connect") !== "mac" || !/^[0-9a-f]{64}$/.test(state)) return null;
  return { state, name: (query.get("name") || "").replace(/[^\p{L}\p{N} ’'._-]/gu, "").trim().slice(0, 40) || "Mac" };
}

function ConnectMac({ request }) {
  const { user, apiFetch, signOut } = useAuth();
  const [status, setStatus] = useState("ask");
  const [error, setError] = useState("");

  async function connect() {
    setStatus("busy");
    setError("");
    try {
      const response = await apiFetch("/account/api-keys", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: `Mac app: ${request.name}` }),
      });
      const body = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(typeof body.detail === "string" ? body.detail : "Could not connect this Mac. Try again.");
      setStatus("done");
      window.location.assign(`toksnip://connected?${new URLSearchParams({ state: request.state, key: body.key, email: user.email || "" })}`);
    } catch (issue) {
      setStatus("ask");
      setError(issue.message);
    }
  }

  if (status === "done") {
    return (
      <section className="panel account-connect" role="status">
        <h2>Your Mac is connected</h2>
        <p>Go back to the Toksnip app. If it does not show your account, press Sign in there again.</p>
        <a className="button button-secondary" href="/account">Open your account</a>
      </section>
    );
  }
  return (
    <section className="panel account-connect">
      <h2>Connect “{request.name}” to your account?</h2>
      <p>Signed in as <strong>{user.email}</strong>. Continue only if you just pressed Sign in inside the Toksnip app on this Mac.</p>
      <p>The app gets its own API key and uses it to read your website and API token totals. It does not send this Mac’s
        counts. You can end the key at any time by signing out in the app, or under API keys here.</p>
      {error && <p className="account-error" role="alert">{error}</p>}
      <div>
        <button className="button button-primary" type="button" disabled={status === "busy"} onClick={connect}>{status === "busy" ? "Connecting…" : "Connect this Mac"}</button>
        <button className="button button-secondary" type="button" disabled={status === "busy"} onClick={signOut}>Use another account</button>
      </div>
    </section>
  );
}

export default function Account({ navigate, restoreText }) {
  const { user, loading } = useAuth();
  const [link, setLink] = useState(resetLink);
  const [request, setRequest] = useState(null);
  useEffect(() => setRequest(connectRequest()), []); // after hydration: the prerendered page has no address query
  const onLinkUsed = () => { clearResetLink(); setLink(null); };
  return (
    <div className="account-page">
      {request ? <ToolIntro title="Connect your Mac" description="Sign in to see your website and API totals in the Toksnip app." />
        : <ToolIntro title="Your Toksnip workspace" description="Manage your API keys, track savings and revisit saved results." />}
      {loading ? <div className="panel account-empty account-loading"><span aria-hidden="true" /><p>Checking your session…</p></div> : user && !link && request ? <ConnectMac request={request} /> : user && !link ? <SavedWorkspace navigate={navigate} restoreText={restoreText} /> : <AuthForm navigate={navigate} link={link} onLinkUsed={onLinkUsed} />}
    </div>
  );
}
