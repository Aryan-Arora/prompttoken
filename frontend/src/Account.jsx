import { useEffect, useState } from "react";
import { useAuth } from "./AuthContext.jsx";
import ToolIntro from "./ToolIntro.jsx";
import "./Account.css";

function AuthForm() {
  const { configured, signIn, signUp } = useAuth();
  const [mode, setMode] = useState("signin");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (!configured) {
    return <div className="panel account-empty"><h2>Accounts are not configured</h2><p>This installation still supports anonymous analysis and compression.</p></div>;
  }

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      if (mode === "signup") await signUp(name.trim(), email.trim(), password);
      else await signIn(email.trim(), password);
    } catch (issue) {
      setError(issue.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel account-auth" aria-labelledby="account-auth-title">
      <div className="account-mode" role="tablist" aria-label="Account action">
        <button type="button" role="tab" aria-selected={mode === "signin"} onClick={() => setMode("signin")}>Sign in</button>
        <button type="button" role="tab" aria-selected={mode === "signup"} onClick={() => setMode("signup")}>Create account</button>
      </div>
      <form onSubmit={submit}>
        <h2 id="account-auth-title">{mode === "signin" ? "Welcome back" : "Create your workspace"}</h2>
        <p>Your prompts stay unsaved unless you explicitly choose Save to account.</p>
        {mode === "signup" && <label>Display name<input value={name} onChange={(event) => setName(event.target.value)} required autoComplete="name" /></label>}
        <label>Email<input type="email" value={email} onChange={(event) => setEmail(event.target.value)} required autoComplete="email" /></label>
        <label>Password<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} required minLength={8} autoComplete={mode === "signup" ? "new-password" : "current-password"} /></label>
        {error && <p className="account-error" role="alert">{error}</p>}
        <button className="button button-primary" type="submit" disabled={busy}>{busy ? "Working…" : mode === "signin" ? "Sign in" : "Create account"}</button>
      </form>
    </section>
  );
}

function SavedWorkspace({ navigate, restoreText }) {
  const { user, signOut, apiFetch } = useAuth();
  const [runs, setRuns] = useState([]);
  const [status, setStatus] = useState("Loading saved work…");

  useEffect(() => {
    let active = true;
    apiFetch("/account/runs")
      .then(async (response) => {
        if (!response.ok) throw new Error((await response.json().catch(() => ({}))).detail || "Could not load saved work.");
        return response.json();
      })
      .then((body) => { if (active) { setRuns(body.runs); setStatus(""); } })
      .catch((error) => { if (active) setStatus(error.message); });
    return () => { active = false; };
  }, [apiFetch]);

  async function remove(id) {
    const response = await apiFetch(`/account/runs/${id}`, { method: "DELETE" });
    if (response.ok) setRuns((previous) => previous.filter((run) => run.id !== id));
    else setStatus("Could not delete that saved item.");
  }

  function reopen(event, run) {
    restoreText(run.original_text);
    navigate(event);
  }

  return (
    <div className="account-workspace">
      <section className="panel account-profile">
        <div><span>Signed in as</span><strong>{user.name || user.email}</strong><small>{user.name && user.email}</small></div>
        <button className="button button-secondary" type="button" onClick={signOut}>Sign out</button>
      </section>
      <section className="account-saved" aria-labelledby="saved-work-title">
        <div className="account-saved-heading"><div><h2 id="saved-work-title">Saved work</h2><p>Only results you explicitly save appear here.</p></div><span>{runs.length} saved</span></div>
        {status && <p className="account-status" role="status">{status}</p>}
        {!status && runs.length === 0 && <div className="panel account-empty"><h3>No saved results yet</h3><p>Run Analyze or Compress, then choose Save to account.</p></div>}
        <div className="account-run-grid">
          {runs.map((run) => (
            <article className="panel account-run" key={run.id}>
              <div><span className="account-kind">{run.kind}</span><time dateTime={run.created_at}>{new Date(run.created_at).toLocaleString()}</time></div>
              <h3>{run.title}</h3>
              <p>{run.original_text.replace(/\s+/g, " ").slice(0, 150)}{run.original_text.length > 150 ? "…" : ""}</p>
              <div className="account-run-actions">
                <a className="button button-secondary" href={run.kind === "analysis" ? "/analyze" : "/compress"} onClick={(event) => reopen(event, run)}>Open prompt</a>
                <button type="button" onClick={() => remove(run.id)}>Delete</button>
              </div>
            </article>
          ))}
        </div>
      </section>
    </div>
  );
}

export default function Account({ navigate, restoreText }) {
  const { user, loading } = useAuth();
  return (
    <div className="account-page">
      <ToolIntro title="Your Toksnip workspace" description="Save selected analyses and compression results across devices without changing the anonymous workflow." />
      {loading ? <div className="panel account-empty"><p>Checking your session…</p></div> : user ? <SavedWorkspace navigate={navigate} restoreText={restoreText} /> : <AuthForm />}
    </div>
  );
}
