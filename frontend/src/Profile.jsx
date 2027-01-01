import { useEffect, useState } from "react";
import { AuthForm } from "./Account.jsx";
import { useAuth } from "./AuthContext.jsx";
import SignInRefused from "./SignInRefused.jsx";
import ToolIntro from "./ToolIntro.jsx";
import { initials } from "./initials.js";
import "./Profile.css";

const PLAN_NAMES = { free: "Free", pro: "Pro", team: "Team" };

function longDate(value) {
  const date = new Date(value);
  return value && !Number.isNaN(date.getTime())
    ? date.toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" }) : "";
}

function NameRow() {
  const { user, changeName } = useAuth();
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);

  async function save(event) {
    event.preventDefault();
    const next = name.trim();
    if (!next) return setError("Enter a name.");
    setBusy(true);
    setError("");
    try {
      if (next !== user.name) await changeName(next);
      setEditing(false);
      setSaved(true);
    } catch (issue) {
      setError(issue.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="profile-row">
      <dt>Name</dt>
      <dd>
        {editing ? (
          <form className="profile-form" onSubmit={save}>
            <label>Your name<input value={name} onChange={(event) => setName(event.target.value)} maxLength={100} required autoFocus autoComplete="name" /></label>
            {error && <p className="account-error" role="alert">{error}</p>}
            <div className="profile-actions">
              <button className="button button-primary" type="submit" disabled={busy}>{busy ? "Saving…" : "Save name"}</button>
              <button className="button button-secondary" type="button" disabled={busy} onClick={() => setEditing(false)}>Cancel</button>
            </div>
          </form>
        ) : (
          <>
            <span>{user.name || "Not set"}{saved && <small role="status">Saved</small>}</span>
            <button className="profile-edit" type="button" onClick={() => { setName(user.name || ""); setError(""); setSaved(false); setEditing(true); }}>Edit name</button>
          </>
        )}
      </dd>
    </div>
  );
}

function PasswordRow() {
  const { user, changePassword } = useAuth();
  const [editing, setEditing] = useState(false);
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);

  function close() {
    setEditing(false);
    setCurrent("");
    setNext("");
    setError("");
  }

  async function save(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await changePassword(current, next);
      close();
      setSaved(true);
    } catch (issue) {
      setError(issue.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="profile-row">
      <dt>Password</dt>
      <dd>
        {editing ? (
          <form className="profile-form" onSubmit={save}>
            {/* Tells password managers which saved login to update. */}
            <input type="hidden" name="username" autoComplete="username" value={user.email} readOnly />
            <label>Current password<input type="password" value={current} onChange={(event) => setCurrent(event.target.value)} required autoFocus autoComplete="current-password" /></label>
            <label>New password<input type="password" value={next} onChange={(event) => setNext(event.target.value)} required minLength={8} maxLength={128} autoComplete="new-password" /><small>At least 8 characters. You will be signed out on your other devices.</small></label>
            {error && <p className="account-error" role="alert">{error}</p>}
            <div className="profile-actions">
              <button className="button button-primary" type="submit" disabled={busy}>{busy ? "Changing…" : "Change password"}</button>
              <button className="button button-secondary" type="button" disabled={busy} onClick={close}>Cancel</button>
            </div>
          </form>
        ) : (
          <>
            <span>{saved ? <span role="status">Password changed</span> : "Hidden"}</span>
            <button className="profile-edit" type="button" onClick={() => { setSaved(false); setEditing(true); }}>Change password</button>
          </>
        )}
      </dd>
    </div>
  );
}

function PlanRow({ navigate }) {
  const { apiFetch } = useAuth();
  const [plan, setPlan] = useState("Loading…");

  useEffect(() => {
    let live = true;
    apiFetch("/account/billing")
      .then((response) => { if (!response.ok) throw new Error(); return response.json(); })
      .then((body) => live && setPlan(`${PLAN_NAMES[body.plan] || body.plan}${body.team_owner ? " (team member)" : ""}`))
      .catch(() => live && setPlan("Could not load your plan"));
    return () => { live = false; };
  }, [apiFetch]);

  return (
    <div className="profile-row">
      <dt>Plan</dt>
      <dd><span>{plan}</span><a className="profile-edit" href="/account" onClick={navigate}>Manage on dashboard</a></dd>
    </div>
  );
}

function DeleteAccount({ restoreText }) {
  const { deleteAccount } = useAuth();
  const [open, setOpen] = useState(false);
  const [phrase, setPhrase] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function remove(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await deleteAccount(password);
      restoreText("");
      window.history.pushState(null, "", "/");
      window.dispatchEvent(new PopStateEvent("popstate"));
      window.scrollTo(0, 0);
    } catch (issue) {
      setError(issue.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel account-danger" aria-labelledby="delete-account-title">
      <div>
        <h2 id="delete-account-title">Delete account</h2>
        <p>This permanently deletes every saved prompt and result, your usage counts, API keys and any savings shared from connected computers, then your sign-in. This cannot be undone.</p>
      </div>
      {!open ? (
        <button className="button account-danger-button" type="button" onClick={() => setOpen(true)}>Delete account…</button>
      ) : (
        <form className="account-danger-form" onSubmit={remove}>
          <label>Type <strong>DELETE</strong> to confirm<input value={phrase} onChange={(event) => setPhrase(event.target.value)} autoComplete="off" required /></label>
          <label>Current password<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="current-password" required /></label>
          {error && <p className="account-error" role="alert">{error}</p>}
          <div>
            <button className="button account-danger-button" type="submit" disabled={phrase !== "DELETE" || !password || busy}>{busy ? "Deleting…" : "Permanently delete account"}</button>
            <button className="button button-secondary" type="button" disabled={busy} onClick={() => { setOpen(false); setPhrase(""); setPassword(""); setError(""); }}>Cancel</button>
          </div>
        </form>
      )}
    </section>
  );
}

function Details({ navigate, restoreText }) {
  const { user, signOut } = useAuth();
  const since = longDate(user.createdAt);
  return (
    <div className="account-workspace">
      <section className="panel profile-card" aria-labelledby="profile-name">
        <div className="profile-head">
          <span className="profile-avatar" aria-hidden="true">{initials(user)}</span>
          <div>
            <h2 id="profile-name">{user.name || user.email}</h2>
            {since && <p>Member since {since}</p>}
          </div>
          <button className="button button-secondary" type="button" onClick={signOut}>Sign out</button>
        </div>
        <dl className="profile-rows">
          <NameRow />
          <div className="profile-row"><dt>Email</dt><dd><span>{user.email}</span></dd></div>
          <PasswordRow />
          <PlanRow navigate={navigate} />
        </dl>
      </section>
      <DeleteAccount restoreText={restoreText} />
    </div>
  );
}

export default function Profile({ navigate, restoreText }) {
  const { user, loading, refused } = useAuth();
  return (
    <div className="account-page">
      <ToolIntro title="Your profile" description="Your name, email, password and plan." />
      {loading ? <div className="panel account-empty account-loading"><span aria-hidden="true" /><p>Checking your session…</p></div>
        : !user ? <AuthForm navigate={navigate} link={null} onLinkUsed={() => {}} />
        : refused ? <SignInRefused /> : <Details navigate={navigate} restoreText={restoreText} />}
    </div>
  );
}
