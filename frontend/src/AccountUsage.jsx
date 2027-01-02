import Activity from "./Activity.jsx";
import { track } from "./analytics.js";
import { useEffect, useState } from "react";
import { useAuth } from "./AuthContext.jsx";
import { API_URL } from "./api.js";
import { priceLabel, showsRupees } from "./prices.js";

function number(value) {
  return Number(value || 0).toLocaleString();
}

async function readError(response, fallback) {
  const body = await response.json().catch(() => ({}));
  return typeof body.detail === "string" ? body.detail : fallback;
}

function dollars(value) {
  if (value >= 100) return `$${Math.round(value).toLocaleString()}`;
  if (value >= 0.01) return `$${value.toFixed(2)}`;
  return value > 0 ? "< $0.01" : "$0.00";
}

function SavedTokens({ count }) {
  const [shown, setShown] = useState(() => window.matchMedia("(prefers-reduced-motion: reduce)").matches ? count : 0);
  useEffect(() => {
    if (!count || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setShown(count);
      return;
    }
    const start = performance.now();
    let frame;
    function tick(now) {
      const t = Math.min(1, Math.max(0, (now - start) / 520));
      setShown(Math.round(count * (1 - (1 - t) ** 3)));
      if (t < 1) frame = requestAnimationFrame(tick);
    }
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [count]);
  return <dd aria-label={number(count)}><span aria-hidden="true">{number(shown)}</span></dd>;
}

export function SavingsPanel({ navigate }) {
  const { apiFetch } = useAuth();
  const [days, setDays] = useState(30);
  const [data, setData] = useState(null);
  const [settings, setSettings] = useState(null);
  const [customPrice, setCustomPrice] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [priceChanges, setPriceChanges] = useState(0);

  useEffect(() => {
    let live = true;
    setError("");
    setData(null);
    apiFetch(`/account/usage?days=${days}`)
      .then(async (response) => {
        if (!response.ok) throw new Error(await readError(response, "Could not load your savings."));
        return response.json();
      })
      .then((body) => live && setData(body))
      .catch((issue) => live && setError(issue.message));
    return () => { live = false; };
  }, [apiFetch, days, priceChanges]);

  useEffect(() => {
    apiFetch("/account/settings")
      .then((response) => (response.ok ? response.json() : null))
      .then((body) => {
        if (!body) return;
        setSettings(body);
        setCustomPrice(String(body.price_per_million));
      })
      .catch(() => {});
  }, [apiFetch]);

  async function save(change) {
    setSaving(true);
    setError("");
    try {
      const response = await apiFetch("/account/settings", {
        method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(change),
      });
      if (!response.ok) throw new Error(await readError(response, "Could not save that."));
      const body = await response.json();
      setSettings((current) => ({ ...current, ...body }));
      setCustomPrice(String(body.price_per_million));
      if (body.price_per_million !== settings?.price_per_million) setPriceChanges((count) => count + 1);
      if ("weekly_email" in change) track("weekly_email_toggled", { on: change.weekly_email ? "yes" : "no" });
    } catch (issue) {
      setError(issue.message);
    } finally {
      setSaving(false);
    }
  }

  const money = data?.money?.dollars_saved ?? 0;
  const allowance = data?.api_allowance;
  const presets = settings?.price_presets || [];

  return (
    <section className="panel account-savings" aria-labelledby="savings-title">
      <div className="account-section-heading">
        <div>
          <h2 id="savings-title">Savings</h2>
          <p>Your signed-in web and API runs. Dollar estimates use a sample or custom input rate.</p>
        </div>
        <select aria-label="Period" value={days} onChange={(event) => setDays(Number(event.target.value))}>
          <option value={7}>Last 7 days</option>
          <option value={30}>Last 30 days</option>
          <option value={90}>Last 90 days</option>
        </select>
      </div>
      {error && <p className="account-error" role="alert">{error}</p>}
      {!data && !error && <div className="account-usage-load" role="status">Loading savings…</div>}
      {data && (
        <>
          <dl className="account-stats">
            <div><dt>{data.tokens_saved < 0 ? "Tokens added" : "Tokens saved"}</dt><SavedTokens count={Math.abs(data.tokens_saved)} /></div>
            <div><dt>{data.tokens_saved < 0 ? "Longer by" : "Shorter by"}</dt><dd>{data.tokens_before ? `${Number((100 * Math.abs(data.tokens_saved) / data.tokens_before).toFixed(1))}%` : "0%"}</dd></div>
            <div><dt>{money < 0 ? "Est. extra cost" : "Est. savings"}</dt><dd>{dollars(Math.abs(money))}</dd></div>
            <div><dt>Compressions</dt><dd>{number(data.requests)}</dd></div>
          </dl>
          <Activity key={data.days} data={data} navigate={navigate} />
          {settings && (
            <div className="account-price-row">
              <label className="account-price">
                Priced as
                <select
                  value={settings.price_model || "custom"}
                  disabled={saving}
                  onChange={(event) => event.target.value !== "custom" && save({ price_model: event.target.value })}
                >
                  {presets.map((p) => (
                    <option key={p.model} value={p.model}>{p.model} · ${p.per_million} per million</option>
                  ))}
                  <option value="custom">My own price</option>
                </select>
              </label>
              <label className="account-price">
                $ per million input tokens
                <input
                  type="number" min="0" step="0.01" value={customPrice} disabled={saving}
                  onChange={(event) => setCustomPrice(event.target.value)}
                  onBlur={() => {
                    const value = Number(customPrice);
                    if (customPrice !== "" && value >= 0 && value !== settings.price_per_million) save({ price_per_million: value });
                  }}
                />
              </label>
            </div>
          )}
          {settings && <p className="account-muted">Estimates use sample rates from {settings.prices_as_of}. Enter your provider rate for a closer estimate.</p>}
          {allowance?.monthly_tokens > 0 && (
            <label className="account-muted account-quota">
              Monthly API allowance · {number(allowance.used_this_month)} of {number(allowance.monthly_tokens)} input tokens
              <progress value={allowance.used_this_month} max={allowance.monthly_tokens}/>
            </label>
          )}
          {settings?.weekly_email_available && (
            <label className="account-weekly">
              <input
                type="checkbox" checked={settings.weekly_email} disabled={saving || !settings.email_on_account}
                onChange={(event) => save({ weekly_email: event.target.checked })}
              />
              <span>
                Email me every Monday with what I saved
                {settings.weekly_email && settings.email ? ` (to ${settings.email})` : ""}.
                {!settings.email_on_account && " Your account has no email address."}
                {" "}Only counts, never prompts. Your address is kept only while this is on.
              </span>
            </label>
          )}
        </>
      )}
    </section>
  );
}

export function ApiKeysPanel() {
  const { apiFetch } = useAuth();
  const [keys, setKeys] = useState(null);
  const [name, setName] = useState("");
  const [fresh, setFresh] = useState(null);
  const [copied, setCopied] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);

  async function load() {
    const response = await apiFetch("/account/api-keys");
    if (!response.ok) throw new Error(await readError(response, "Could not load your API keys."));
    setKeys((await response.json()).keys);
  }

  useEffect(() => { load().catch((issue) => setStatus(issue.message)); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  async function create(event) {
    event.preventDefault();
    setBusy(true);
    setStatus("");
    try {
      const response = await apiFetch("/account/api-keys", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: name.trim() }),
      });
      if (!response.ok) throw new Error(await readError(response, "Could not create a key."));
      setFresh(await response.json());
      setCopied(false);
      setConfirming(false);
      track("api_key_created");
      setName("");
      await load();
    } catch (issue) {
      setStatus(issue.message);
    } finally {
      setBusy(false);
    }
  }

  async function copyKey() {
    try {
      await navigator.clipboard.writeText(fresh.key);
      setCopied(true);
      setConfirming(false);
      setStatus("Key copied. Press Done to hide it.");
    } catch {
      setStatus("Copy failed. Select the key and copy it.");
    }
  }

  // The key can't be shown again, so ask first unless the copy button worked.
  function hideKey(event) {
    if (event.detail > 1) return; // the second half of a double click must not answer the question
    if (!copied && !confirming) {
      setConfirming(true);
      setStatus("Have you saved this key? You can't see it again after you hide it.");
      return;
    }
    setFresh(null);
    setStatus("Key hidden.");
  }

  async function revoke(id) {
    const response = await apiFetch(`/account/api-keys/${id}`, { method: "DELETE" });
    if (!response.ok) return setStatus(await readError(response, "Could not revoke the key."));
    if (fresh?.id === id) setFresh(null);
    await load();
  }

  const active = keys?.filter((key) => !key.revoked_at) || [];
  const example = `curl ${API_URL.startsWith("http") ? API_URL : `${window.location.origin}${API_URL}`}/v1/compress \\
  -H "Authorization: Bearer ${fresh?.key || "tks_your_key"}" \\
  -H "Content-Type: application/json" \\
  -d '{"text": "Your long prompt here", "method": "auto"}'`;

  return (
    <section className="panel account-keys" aria-labelledby="keys-title">
      <div className="account-section-heading">
        <div>
          <h2 id="keys-title">API keys</h2>
          <p>Call Toksnip from your own code. Each key shares your monthly allowance.</p>
        </div>
      </div>
      <form className="account-key-form" onSubmit={create}>
        <label htmlFor="key-name">Key name</label>
        <input id="key-name" value={name} maxLength={60} placeholder="For example: laptop, CI" onChange={(event) => setName(event.target.value)} required />
        <button className="button button-primary" type="submit" disabled={busy || !name.trim()}>{busy ? "Creating…" : "Create key"}</button>
      </form>
      {fresh && (
        <div className="account-fresh-key" role="status">
          <strong>Copy this key now. It is shown only once.</strong>
          <code>{fresh.key}</code>
          <div className="account-fresh-key-actions">
            <button className="button button-secondary" type="button" onClick={copyKey}>Copy key</button>
            <button className="button button-secondary" type="button" onClick={hideKey}>{confirming ? "I saved it, hide it" : "Done"}</button>
          </div>
        </div>
      )}
      {status && <p className="account-status" role="status">{status}</p>}
      {keys && active.length === 0 && <p className="account-muted">No keys yet. Name one above to create your first. You only need a key to call Toksnip from your own code.</p>}
      {active.length > 0 && (
        <ul className="account-key-list">
          {active.map((key) => (
            <li key={key.id}>
              <div><strong>{key.name}</strong><code>{key.prefix}…</code></div>
              <small>Created {new Date(key.created_at).toLocaleDateString()} · {key.last_used_at ? `last used ${new Date(key.last_used_at).toLocaleDateString()}` : "never used"}</small>
              <button className="button button-secondary" type="button" onClick={() => revoke(key.id)}>Revoke</button>
            </li>
          ))}
        </ul>
      )}
      <details className="account-key-example">
        <summary>Example request</summary>
        <pre><code>{example}</code></pre>
      </details>
    </section>
  );
}

const PLAN_NAMES = { free: "Free", pro: "Pro", team: "Team" };

/** `chosen` is the plan picked in the Mac app, if any. Its button comes first. */
export function PlanPanel({ chosen = "pro" }) {
  const { apiFetch } = useAuth();
  const [state, setState] = useState(null);
  const [catalog, setCatalog] = useState({ plans: [], currencies: { usd: [], inr: [] } });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const query = new URLSearchParams(window.location.search);
  // Dodo sends people back to one address and adds the outcome as `status`.
  const outcome = query.get("status");
  const returned = query.get("billing") !== "returned" ? query.get("billing")
    : ["active", "succeeded"].includes(outcome) ? "success"
    : ["failed", "cancelled", "expired"].includes(outcome) ? "failed" : "waiting";

  useEffect(() => {
    let live = true;
    Promise.all([
      apiFetch("/account/billing").then(async (r) => {
        if (!r.ok) throw new Error(await readError(r, "Could not load your plan."));
        return r.json();
      }),
      apiFetch("/billing/plans").then((r) => (r.ok ? r.json() : { plans: [] })),
    ])
      .then(([billing, plans]) => {
        if (!live) return;
        setState(billing);
        setCatalog({ plans: plans.plans || [], currencies: plans.currencies || { usd: [], inr: [] }, country: plans.country });
      })
      .catch((issue) => live && setError(issue.message));
    return () => { live = false; };
  }, [apiFetch]);

  async function go(path, body) {
    setBusy(true);
    setError("");
    try {
      const response = await apiFetch(path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body || {}),
      });
      if (!response.ok) throw new Error(await readError(response, "Could not open the payment page."));
      window.location.assign((await response.json()).url);
    } catch (issue) {
      setError(issue.message);
      setBusy(false);
    }
  }

  async function cancel() {
    if (!window.confirm("Cancel your plan? It stays active until the end of the period you paid for.")) return;
    setBusy(true);
    setError("");
    try {
      const response = await apiFetch("/account/billing/cancel", { method: "POST" });
      if (!response.ok) throw new Error(await readError(response, "Could not cancel."));
      setState(await response.json());
    } catch (issue) {
      setError(issue.message);
    } finally {
      setBusy(false);
    }
  }

  const currency = catalog.currencies.usd?.length || !catalog.currencies.inr?.length ? "usd" : "inr";
  const open = catalog.currencies[currency] || [];
  const paid = catalog.plans.filter((p) => p.id !== "free").sort((a, b) => (b.id === chosen) - (a.id === chosen));
  const ends = state?.current_period_end ? new Date(state.current_period_end).toLocaleDateString() : null;

  return (
    <section className="panel account-plan" aria-labelledby="plan-title">
      <div className="account-section-heading">
        <div>
          <h2 id="plan-title">Plan</h2>
          <p>Your plan sets how many input tokens a month your API keys can compress. The website stays free.</p>
        </div>
      </div>
      {returned === "success" && <p className="account-notice" role="status">Thanks! Your payment went through. Your plan updates within a minute. Refresh this page if it still shows the old one.</p>}
      {returned === "failed" && <p className="account-error" role="alert">The payment did not go through, so your plan has not changed. You can try again below.</p>}
      {returned === "waiting" && <p className="account-muted" role="status">Your payment is still being confirmed. Refresh this page in a minute to see your plan.</p>}
      {returned === "cancelled" && <p className="account-muted" role="status">Checkout was cancelled. Nothing was charged.</p>}
      {error && <p className="account-error" role="alert">{error}</p>}
      {state && (
        <>
          <dl className="account-stats">
            <div><dt>Current plan</dt><dd>{PLAN_NAMES[state.plan] || state.plan}{state.team_owner ? " (team member)" : ""}</dd></div>
            <div><dt>API tokens a month</dt><dd>{number(state.monthly_tokens)}{state.plan === "team" ? " shared" : ""}</dd></div>
            {ends && state.own_plan !== "free" && <div><dt>{state.status === "canceling" ? "Ends on" : "Renews on"}</dt><dd>{ends}</dd></div>}
          </dl>
          {state.status === "past_due" && <p className="account-error">The last payment failed. Update your payment method under Manage billing to keep your plan.</p>}
          {state.status === "on_hold" && <p className="account-error">Your paid plan is on hold, usually because a payment failed. Open Manage billing to restart it.</p>}
          <div className="account-plan-actions">
            {state.own_plan === "free" && state.status !== "on_hold" && !state.team_owner && paid.map((plan) => (
              open.includes(plan.id) ? (
                <button key={plan.id} className={plan.id === chosen ? "button button-primary" : "button button-secondary"} type="button" disabled={busy}
                  onClick={() => go("/account/billing/checkout", { plan: plan.id, currency })}>
                  {plan.name} · {priceLabel(plan, showsRupees(catalog.country))} · {number(plan.monthly_tokens)} tokens a month{plan.seats > 1 ? ` for up to ${plan.seats} people` : ""}
                </button>
              ) : null
            ))}
            {state.own_plan === "free" && !state.team_owner && open.length === 0 && paid.length > 0 && (
              <p className="account-muted">Paid plans are coming soon: Pro ({number(paid[0]?.monthly_tokens)} API tokens a month) and Team (shared by up to {paid[1]?.seats || 5} people).</p>
            )}
            {state.can_manage && (
              <button className="button button-secondary" type="button" disabled={busy} onClick={() => go("/account/billing/portal")}>
                Manage billing
              </button>
            )}
            {state.can_cancel_here && (
              <button className="button button-secondary" type="button" disabled={busy} onClick={cancel}>Cancel plan</button>
            )}
          </div>
          {state.own_plan === "free" && !state.team_owner && open.length > 0 && (
            <p className="account-muted">Your billing country sets the price at checkout: rupees in India, US dollars elsewhere. Plans renew monthly until you cancel. By upgrading you agree to the <a href="/terms">terms</a> and the <a href="/refunds">cancellation and refund policy</a>.</p>
          )}
          <p className="account-muted">Payments are handled by the payment provider; Toksnip never sees your card or UPI details.</p>
        </>
      )}
    </section>
  );
}

export function TeamPanel() {
  const { apiFetch, user } = useAuth();
  const [team, setTeam] = useState(null);
  const [invite, setInvite] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const joinCode = new URLSearchParams(window.location.search).get("join");

  async function load() {
    const response = await apiFetch("/account/team");
    if (response.ok) setTeam(await response.json());
  }

  useEffect(() => { load().catch(() => {}); }, [apiFetch]); // eslint-disable-line react-hooks/exhaustive-deps

  async function call(path, method = "POST", body) {
    setBusy(true);
    setError("");
    try {
      const response = await apiFetch(path, {
        method, headers: { "Content-Type": "application/json" }, body: body ? JSON.stringify(body) : undefined,
      });
      if (!response.ok) throw new Error(await readError(response, "That did not work."));
      return response.status === 204 ? null : await response.json();
    } catch (issue) {
      setError(issue.message);
      return undefined;
    } finally {
      setBusy(false);
    }
  }

  async function join() {
    const result = await call("/account/team/join", "POST", { code: joinCode });
    if (result !== undefined) {
      setNotice("You joined the team. Its shared allowance now applies to your API keys.");
      window.history.replaceState(null, "", "/account");
      await load();
    }
  }

  async function createInvite() {
    const result = await call("/account/team/invites");
    if (result) {
      setInvite(result);
      await load();
    }
  }

  if (!team) return null;
  if (team.role === "none" && !joinCode) return null;

  return (
    <section className="panel account-team" aria-labelledby="team-title">
      <div className="account-section-heading">
        <div>
          <h2 id="team-title">Team</h2>
          <p>Everyone on a Team plan shares one monthly API allowance. Each person uses their own account and API keys.</p>
        </div>
      </div>
      {error && <p className="account-error" role="alert">{error}</p>}
      {notice && <p className="account-notice" role="status">{notice}</p>}
      {joinCode && team.role === "none" && (
        <div className="account-plan-actions">
          <p>You were invited to join a team{user?.email ? ` as ${user.email}` : ""}.</p>
          <button className="button" type="button" disabled={busy} onClick={join}>Join the team</button>
        </div>
      )}
      {team.role === "member" && (
        <>
          <p>{team.active ? "You are on a team and use its shared allowance." : "Your team's plan is not active, so your own plan applies for now."}</p>
          <button className="button button-secondary" type="button" disabled={busy}
            onClick={async () => { if (window.confirm("Leave the team?") && (await call("/account/team/leave")) !== undefined) await load(); }}>
            Leave team
          </button>
        </>
      )}
      {team.role === "owner" && (
        <>
          <p className="account-muted">{team.seats_used} of {team.seats} seats used{team.pending_invites ? `, ${team.pending_invites} invite${team.pending_invites > 1 ? "s" : ""} waiting` : ""}.</p>
          <ul className="account-team-list">
            <li><span>You (owner)</span></li>
            {team.members.map((member) => (
              <li key={member.id}>
                <span>{member.email || "Member"}</span>
                <small>joined {new Date(member.joined_at).toLocaleDateString()}</small>
                <button className="button button-secondary" type="button" disabled={busy}
                  onClick={async () => { if (window.confirm(`Remove ${member.email || "this member"}?`) && (await call(`/account/team/members/${encodeURIComponent(member.id)}`, "DELETE")) !== undefined) await load(); }}>
                  Remove
                </button>
              </li>
            ))}
          </ul>
          <button className="button" type="button" disabled={busy || team.seats_used + team.pending_invites >= team.seats} onClick={createInvite}>
            Create an invite link
          </button>
          {invite && (
            <div className="account-invite">
              <p>Send this link to one person. It works once and expires on {new Date(invite.expires_at).toLocaleDateString()}.</p>
              <code>{invite.url}</code>
              <button className="button button-secondary" type="button" onClick={() => navigator.clipboard?.writeText(invite.url)}>Copy</button>
            </div>
          )}
        </>
      )}
    </section>
  );
}

async function sha256Hex(text) {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return Array.from(new Uint8Array(digest)).map((b) => b.toString(16).padStart(2, "0")).join("");
}

export function AuditPanel() {
  const { apiFetch } = useAuth();
  const [rows, setRows] = useState(null);
  const [error, setError] = useState("");
  const [check, setCheck] = useState("");
  const [match, setMatch] = useState(null);

  useEffect(() => {
    let live = true;
    apiFetch("/account/audit?limit=100")
      .then(async (response) => {
        if (!response.ok) throw new Error(await readError(response, "Could not load the audit log."));
        return response.json();
      })
      .then((body) => live && setRows(body.receipts))
      .catch((issue) => live && setError(issue.message));
    return () => { live = false; };
  }, [apiFetch]);

  async function verify(event) {
    event.preventDefault();
    if (!check) return;
    const hash = await sha256Hex(check);
    const found = (rows || []).filter((r) => r.original_sha256 === hash || r.compressed_sha256 === hash);
    setMatch({ hash, found });
  }

  function download() {
    const blob = new Blob([JSON.stringify(rows, null, 2)], { type: "application/json" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = "toksnip-audit.json";
    link.click();
    URL.revokeObjectURL(link.href);
  }

  return (
    <section className="panel account-audit" aria-labelledby="audit-title">
      <div className="account-section-heading">
        <div>
          <h2 id="audit-title">Audit log</h2>
          <p>Each receipt records the method, warnings and SHA-256 fingerprints of your input and output. Verify a match locally without storing the text in this log.</p>
        </div>
        {rows?.length > 0 && <button className="button button-secondary" type="button" onClick={download}>Download JSON</button>}
      </div>
      {error && <p className="account-error" role="alert">{error}</p>}
      {rows && rows.length === 0 && <p className="account-muted">No receipts yet. They start with your next compression while signed in or with an API key.</p>}
      {rows && rows.length > 0 && (
        <>
          <form className="account-verify" onSubmit={verify}>
            <label htmlFor="audit-check">Check a text against your receipts (hashed in your browser; nothing is sent)</label>
            <textarea id="audit-check" rows={3} value={check} onChange={(e) => { setCheck(e.target.value); setMatch(null); }} placeholder="Paste an original prompt or a compressed result" />
            <button className="button button-secondary" type="submit" disabled={!check}>Check</button>
            {match && (match.found.length
              ? <p className="account-notice" role="status">Matches {match.found.length} receipt{match.found.length > 1 ? "s" : ""}: {match.found.map((r) => `${new Date(r.created_at).toLocaleString()} (${r.original_sha256 === match.hash ? "original" : "result"})`).join(", ")}.</p>
              : <p className="account-muted" role="status">No receipt matches this exact text (fingerprint {match.hash.slice(0, 12)}…). Any change, even one space, gives a different fingerprint.</p>)}
          </form>
          <div className="account-audit-table" role="region" aria-label="Receipts" tabIndex={0}>
            <table>
              <thead><tr><th>When</th><th>Where</th><th>Method</th><th>Tokens</th><th>Removed</th><th>Warnings</th><th>Before / after</th></tr></thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.receipt_id}>
                    <td>{new Date(r.created_at).toLocaleString()}</td>
                    <td>{r.source === "api" ? "API" : "Website"}</td>
                    <td>{r.route ? `${r.method} → ${r.route}` : r.method}</td>
                    <td>{number(r.tokens_before)} → {number(r.tokens_after)}</td>
                    <td>{r.removed_spans ?? "–"}</td>
                    <td>{r.warning_codes.length ? r.warning_codes.join(", ").replaceAll("_", " ") : "none"}</td>
                    <td><code title={`${r.original_sha256}\n${r.compressed_sha256}`}>{r.original_sha256.slice(0, 8)} / {r.compressed_sha256.slice(0, 8)}</code></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}
