import { useCallback, useEffect, useState } from "react";
import { API_URL, friendlyError } from "./api.js";
import { priceLabel, showsRupees } from "./prices.js";
import { origin } from "./search.js";

// The Mac app's own screens. They read the counts desktop/stats_api.py keeps on this Mac and, once the
// person signs in, their account's website and API totals and its plan.

const PERIODS = [7, 30, 90];
const KINDS = {
  logs: "Logs", code: "Code", rules: "Written prompts", prose: "Written prompts", lm: "Written prompts",
  hybrid: "Written prompts", query: "Documents with a question", question: "Documents with a question",
  question_lm: "Documents with a question", ranker: "Documents with a question",
  math: "Math, left as it was", skip: "Already lean",
};
const WARNINGS = {
  aggressive_word_pruning: "Words cut on Aggressive",
  code_changed: "Code was edited",
  functions_shortened: "Functions shortened",
  possible_meaning_change: "Meaning may have changed",
  protected_span_out_of_range: "A protected part did not fit",
  risky_items_removed: "Names, numbers or limits cut",
  untested_language: "Language not tested",
};
const CLIENTS = { "claude-code": "Claude Code", cursor: "Cursor", "cursor-vscode": "Cursor" };

const kindOf = (route) => KINDS[route] || "Other";
const placeOf = ({ source, client }) => source === "app" ? "App window" : source === "shortcut" ? "Shortcut"
  : source === "web" ? "Website" : source === "api" ? (client ? `API: ${client}` : "API")
  : CLIENTS[client?.toLowerCase()] || client || "Other assistants";
const count = (n) => n.toLocaleString();
const short = (n) => n < 10_000 ? count(n) : new Intl.NumberFormat(undefined, { notation: "compact", maximumFractionDigits: 1 }).format(n);
const saved = (row) => row.tokens_before - row.tokens_after;
const percent = (row) => `${row.tokens_before ? Math.round(100 * saved(row) / row.tokens_before) : 0}%`;
const plural = (n, word) => `${count(n)} ${word}${n === 1 ? "" : "s"}`;
const dayLabel = (day) => new Date(`${day}T12:00:00`).toLocaleDateString(undefined, { month: "short", day: "numeric" });

function add(rows) {
  return rows.reduce((sum, row) => ({
    runs: sum.runs + row.runs,
    tokens_before: sum.tokens_before + row.tokens_before,
    tokens_after: sum.tokens_after + row.tokens_after,
  }), { runs: 0, tokens_before: 0, tokens_after: 0 });
}

/** Rows that share a name become one, most tokens saved first. */
function grouped(rows, nameOf) {
  const groups = new Map();
  for (const row of rows) groups.set(nameOf(row), [...(groups.get(nameOf(row)) || []), row]);
  return [...groups].map(([name, found]) => ({ name, ...add(found) })).sort((a, b) => saved(b) - saved(a));
}

function when(seconds) {
  const at = new Date(seconds * 1000);
  const time = at.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
  const yesterday = new Date();
  yesterday.setDate(yesterday.getDate() - 1);
  if (at.toDateString() === new Date().toDateString()) return `Today, ${time}`;
  if (at.toDateString() === yesterday.toDateString()) return `Yesterday, ${time}`;
  return `${at.toLocaleDateString(undefined, { month: "short", day: "numeric" })}, ${time}`;
}

async function local(path, options) {
  let response;
  try {
    response = await fetch(`${API_URL}/local${path}`, options);
  } catch (issue) {
    throw new Error(friendlyError(issue));
  }
  if (response.status === 204) return null;
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof body.detail === "string" ? body.detail : friendlyError(null, response.status));
  return body;
}

/** Reads one address again whenever the window comes back to the front, since other apps add counts too. */
function useLocal(path) {
  const [state, setState] = useState({ data: null, error: "" });
  const [attempt, setAttempt] = useState(0);
  const reload = useCallback(() => setAttempt((n) => n + 1), []);
  useEffect(() => {
    let current = true;
    local(path)
      .then((data) => current && setState({ data, error: "" }))
      .catch((issue) => current && setState({ data: null, error: issue.message }));
    return () => { current = false; };
  }, [path, attempt]);
  useEffect(() => {
    window.addEventListener("focus", reload);
    return () => window.removeEventListener("focus", reload);
  }, [reload]);
  return { ...state, reload };
}

/** Asks the Mac app for something the page cannot do: "stats-changed", "sign-in" or "signed-out". */
function tellApp(message) {
  window.webkit?.messageHandlers?.toksnip?.postMessage(message);
}

const VIEWS = [["all", "Everything"], ["mac", "This Mac"], ["account", "Website and API"]];
const timezone = encodeURIComponent(Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC");

function Heading({ title, children, actions }) {
  return (
    <div className="desk-head">
      <div>
        <h1>{title}</h1>
        <p>{children}</p>
      </div>
      {actions}
    </div>
  );
}

function Choices({ label, options, value, onChange }) {
  return (
    <div className="desk-choices" role="group" aria-label={label}>
      {options.map(([id, name]) => (
        <button key={String(id)} type="button" aria-pressed={value === id} onClick={() => onChange(id)}>{name}</button>
      ))}
    </div>
  );
}

function Problem({ message, reload }) {
  return (
    <div className="workspace-notice">
      <p role="alert">{message}</p>
      <button className="button button-secondary" type="button" onClick={reload}>Try again</button>
    </div>
  );
}

function niceTop(value) {
  const unit = 10 ** Math.floor(Math.log10(Math.max(1, value)));
  return [1, 2, 4, 6, 8, 10].map((step) => step * unit).find((top) => top >= value);
}

function DailyChart({ days }) {
  const [picked, setPicked] = useState(null);
  const step = days.length > 45 ? 3 : 1;
  const bars = [];
  for (let n = 0; n < days.length; n += step) {
    const part = days.slice(n, n + step);
    const [first, last] = [dayLabel(part[0].day), dayLabel(part.at(-1).day)];
    bars.push({ key: part[0].day, name: first === last ? first : `${first} to ${last}`, ...add(part) });
  }
  const current = Math.min(picked ?? bars.length - 1, bars.length - 1);
  const top = niceTop(Math.max(...bars.map(saved)));
  const reading = `${bars[current].name}: ${count(saved(bars[current]))} saved in ${plural(bars[current].runs, "compression")}`;

  function onKeyDown(event) {
    const next = { ArrowLeft: current - 1, ArrowRight: current + 1, Home: 0, End: bars.length - 1 }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    setPicked(Math.max(0, Math.min(bars.length - 1, next)));
  }

  return (
    <div className="desk-chart">
      <div className="desk-chart-head">
        <span id="desk-chart-name">Tokens saved {step === 1 ? "per day" : `every ${step} days`}</span>
        <span aria-hidden="true">{reading}</span>
      </div>
      <div className="desk-chart-plot">
        <div className="desk-bars" role="slider" tabIndex={0} aria-labelledby="desk-chart-name" aria-valuemin={1}
          aria-valuemax={bars.length} aria-valuenow={current + 1} aria-valuetext={reading} onKeyDown={onKeyDown}
          onPointerLeave={() => setPicked(null)}>
          {bars.map((bar, n) => (
            <div key={bar.key} className={n === current ? "is-current" : undefined} onPointerEnter={() => setPicked(n)}>
              <span style={{ height: `${100 * Math.max(0, saved(bar)) / top}%` }} />
            </div>
          ))}
        </div>
        <div className="desk-axis" aria-hidden="true"><span>{short(top)}</span>{top > 1 && <span>{short(top / 2)}</span>}<span>0</span></div>
      </div>
      <div className="desk-chart-ends" aria-hidden="true"><span>{dayLabel(days[0].day)}</span><span>Today</span></div>
    </div>
  );
}

function FirstVisit({ enabled, signedIn, navigate }) {
  return (
    <>
      <Heading title="Stats">{enabled ? "Nothing counted yet. Your first compression shows up here."
        : "Counting is off. Turn it on in Settings to see your stats here."}</Heading>
      <div className="desk-cards">
        <section className="panel">
          <h2>Use the shortcut in any app</h2>
          <p>Type a prompt and press your shortcut. Toksnip shows the long and the short version side by side before anything changes. For a long document, copy it and press your shortcut in the chat box instead of ⌘V.</p>
          <a className="button button-primary" href="/compress?example=prompt" onClick={navigate}>Try it on a sample</a>
        </section>
        <section className="panel">
          <h2>Add it to Claude Code or Cursor</h2>
          <p>They read long logs and files through Toksnip on this Mac. With version 0.3.0 or later, those runs appear here too.</p>
          <a className="button button-secondary" href="/mcp" onClick={navigate}>See the setup steps</a>
        </section>
        {!signedIn && (
          <section className="panel">
            <h2>Already have an account?</h2>
            <p>Sign in to see your website and API savings next to this Mac.</p>
            <button className="button button-secondary" type="button" onClick={() => tellApp("sign-in")}>Sign in with your browser</button>
          </section>
        )}
      </div>
    </>
  );
}

export function Stats({ navigate }) {
  const [days, setDays] = useState(30);
  const [view, setView] = useState("all");
  const { data, error, reload } = useLocal(`/stats?days=${days}&view=${view}&timezone=${timezone}`);
  if (error) return <><Heading title="Stats">What Toksnip shortened on this Mac.</Heading><Problem message={error} reload={reload} /></>;
  if (!data) return null;
  if (!data.ever) return <FirstVisit enabled={data.enabled} signedIn={data.account.state === "connected"} navigate={navigate} />;

  const { total, account } = data;
  const signedIn = account.state === "connected";
  const about = !signedIn || view === "mac" ? "What Toksnip shortened on this Mac."
    : view === "account" ? "What you shortened on the website and through your API keys."
      : "This Mac, the website and your API keys.";
  const kinds = grouped(data.kinds, (row) => kindOf(row.route));
  const most = Math.max(1, ...kinds.map(saved));
  return (
    <>
      <Heading title="Stats" actions={(
        <div className="desk-buttons">
          {signedIn && <Choices label="Where it ran" value={view} onChange={setView} options={VIEWS} />}
          <Choices label="Period" value={days} onChange={setDays} options={PERIODS.map((n) => [n, `${n} days`])} />
        </div>
      )}>
        {data.enabled ? about : "Counting on this Mac is off, so new compressions here are not added."}
      </Heading>
      {account.problem && <div className="workspace-notice"><p role="status">{account.problem}</p></div>}
      <section className="panel desk-main">
        <div className="desk-totals">
          <div>
            <h2>Tokens saved</h2>
            <strong>{count(saved(total))}</strong>
          </div>
          <dl>
            <div><dt>Shorter by</dt><dd>{percent(total)}</dd></div>
            <div><dt>Compressions</dt><dd>{count(total.runs)}</dd></div>
            <div><dt>Before and after</dt><dd>{short(total.tokens_before)} → {short(total.tokens_after)}</dd></div>
          </dl>
        </div>
        <DailyChart key={`${days} ${view}`} days={data.days} />
      </section>
      {total.runs > 0 && (
        <div className="desk-split">
          <section className="panel">
            <h2>What you compressed</h2>
            <ul className="desk-kinds">
              {kinds.map((kind) => (
                <li key={kind.name}>
                  <span>{kind.name}</span><span>{count(saved(kind))} saved, {percent(kind)} shorter</span>
                  <i aria-hidden="true" style={{ width: `${100 * Math.max(0, saved(kind)) / most}%` }} />
                </li>
              ))}
            </ul>
          </section>
          <section className="panel">
            <h2>Where it ran</h2>
            <ul className="desk-places">
              {grouped(data.places, placeOf).map((place) => (
                <li key={place.name}><span>{place.name}</span><span>{count(saved(place))} saved</span></li>
              ))}
            </ul>
            {!signedIn && (
              <div className="desk-sign-in">
                <p>Sign in to add what you compress on the website and through your API keys.</p>
                <button className="button button-secondary" type="button" onClick={() => tellApp("sign-in")}>Sign in with your browser</button>
              </div>
            )}
          </section>
        </div>
      )}
      {data.warned > 0 && (
        <section className="panel desk-row">
          <div>
            <h2>{plural(data.warned, "result")} on this Mac had a warning</h2>
            <p>Check what was cut before you use the text.</p>
          </div>
          <a className="button button-secondary" href="/activity?warned=1" onClick={navigate}>Review</a>
        </section>
      )}
      <p className="hint">Counted with the GPT-4o tokenizer when it was one of your choices. Each run in the app window
        counts, also when you repeat the same text. Tokens saved is not an amount on a bill.</p>
    </>
  );
}

export function Runs() {
  const [warned, setWarned] = useState(() => new URLSearchParams(window.location.search).has("warned"));
  const { data, error, reload } = useLocal(`/activity?warned=${warned}`);
  const [older, setOlder] = useState({ runs: [], more: true, error: "" });
  useEffect(() => setOlder({ runs: [], more: true, error: "" }), [data]);
  const runs = [...(data?.runs || []), ...older.runs];

  async function showOlder() {
    try {
      const next = await local(`/activity?warned=${warned}&before=${runs.at(-1).id}`);
      setOlder({ runs: [...older.runs, ...next.runs], more: next.more, error: "" });
    } catch (issue) {
      setOlder({ ...older, error: issue.message });
    }
  }

  return (
    <>
      <Heading title="Activity" actions={<Choices label="Show" value={warned} onChange={setWarned}
        options={[[false, "All"], [true, "With a warning"]]} />}>
        Every compression on this Mac, as token counts. Your text is never kept.
      </Heading>
      {error && <Problem message={error} reload={reload} />}
      {data && !runs.length && <section className="panel desk-row"><p>{warned ? "No result had a warning." : "Nothing counted yet."}</p></section>}
      {runs.length > 0 && (
        <section className="panel desk-table" tabIndex={0} aria-label="Compressions">
          <table>
            <thead><tr>{["When", "Where", "Kind", "Tokens", "Warning"].map((name) => <th key={name} scope="col">{name}</th>)}</tr></thead>
            <tbody>
              {runs.map((run) => (
                <tr key={run.id}>
                  <td>{when(run.at)}</td>
                  <td>{placeOf(run)}</td>
                  <td>{kindOf(run.route)}</td>
                  <td>{count(run.tokens_before)} → {count(run.tokens_after)}</td>
                  <td>{run.warnings.map((code) => WARNINGS[code] || "Check the result").join(". ") || "None"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
      {older.error && <p className="error" role="alert">{older.error}</p>}
      {data?.more && older.more && <button className="button button-secondary desk-more" type="button" onClick={showOlder}>Show older</button>}
    </>
  );
}

function Switch({ title, children, on, disabled, onChange }) {
  return (
    <label className="desk-switch">
      <span><strong>{title}</strong><span>{children}</span></span>
      <input type="checkbox" role="switch" checked={on} disabled={disabled} onChange={(event) => onChange(event.target.checked)} />
    </label>
  );
}

function AccountRow() {
  const { data, error, reload } = useLocal("/account");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  if (error) return <Problem message={error} reload={reload} />;
  if (!data) return null;
  const signedIn = data.state === "connected";

  async function signOut() {
    setBusy(true);
    try {
      const { revoked } = await local("/account", { method: "DELETE" });
      tellApp("signed-out");
      setNotice(revoked ? "" : "Signed out here, but Toksnip could not be reached. Revoke this Mac’s key on your account page.");
    } catch (issue) {
      setNotice(issue.message);
    } finally {
      setBusy(false);
      reload();
    }
  }

  return (
    <section className="panel desk-row">
      <div>
        <h2>{signedIn ? `Signed in as ${data.email || "your account"}` : "Not signed in"}</h2>
        <p role="status">{notice || (signedIn ? "Your website and API totals are added to Stats. Signing in does not send this Mac’s counts."
          : data.state === "expired" ? "This Mac was disconnected from your account. Sign in again to see your website and API totals."
            : "Sign in to add your website and API totals. Signing in does not send this Mac’s counts.")}</p>
      </div>
      {signedIn ? (
        <div className="desk-buttons">
          <a className="button button-secondary" href={`${origin}/account`} target="_blank" rel="noreferrer">Open account</a>
          <button className="button button-secondary" type="button" disabled={busy} onClick={signOut}>{busy ? "Signing out…" : "Sign out"}</button>
        </div>
      ) : <button className="button button-primary" type="button" onClick={() => { setNotice(""); tellApp("sign-in"); }}>Sign in with your browser</button>}
    </section>
  );
}

const STATUS = {
  past_due: "The last payment failed. Update your payment method to keep your plan.",
  on_hold: "Your paid plan is on hold, usually because a payment failed. Open Manage billing to restart it.",
};
const planPage = (choice) => `${origin}/account?plan=${choice}`;

function CurrentPlan({ mine, name }) {
  const limit = mine.monthly_tokens;
  const used = mine.used_this_month;
  const ends = mine.own_plan !== "free" && mine.current_period_end && new Date(mine.current_period_end).toLocaleDateString();
  return (
    <section className="panel desk-main" aria-labelledby="desk-plan-name">
      <div className="desk-row">
        <div>
          <h2 id="desk-plan-name">{name}{mine.team_member ? " (team member)" : ""}</h2>
          <p>{STATUS[mine.status] || (ends ? `${mine.status === "canceling" ? "Ends" : "Renews"} on ${ends}.` : "Your current plan.")}</p>
        </div>
        {mine.can_manage && <a className="button button-secondary" href={planPage("manage")} target="_blank" rel="noreferrer">Manage billing</a>}
      </div>
      <div className="desk-use">
        <p>{limit ? `${count(used)} of ${count(limit)}` : count(used)} API tokens used this month{mine.shared ? " by your team" : ""}</p>
        {limit > 0 && <progress value={Math.min(used, limit)} max={limit} aria-label="API tokens used this month" />}
      </div>
    </section>
  );
}

export function Plan() {
  const { data, error, reload } = useLocal("/plan");
  const [before, setBefore] = useState(null); // the plan at the moment the payment page was opened
  const mine = data?.mine;
  const changed = before && mine && mine.own_plan !== before;
  const waiting = Boolean(before) && !changed;
  useEffect(() => {
    if (!waiting) return;
    const timer = setInterval(reload, 10_000);
    const stop = setTimeout(() => setBefore(null), 20 * 60_000);
    return () => { clearInterval(timer); clearTimeout(stop); };
  }, [waiting, reload]);

  const heading = <Heading title="Plan">Shortening text in this app is free and has no limit. A plan sets how many tokens a month your API keys can shorten.</Heading>;
  if (error) return <>{heading}<Problem message={error} reload={reload} /></>;
  if (!data) return heading;
  const nameOf = (id) => data.plans.find((plan) => plan.id === id)?.name || id;
  const rupees = showsRupees(data.country);
  const paid = data.plans.filter((plan) => plan.id !== "free");
  const canChoose = !mine || (mine.own_plan === "free" && !mine.team_member && mine.status !== "on_hold");
  const anyOnSale = paid.some((plan) => plan.on_sale);

  return (
    <>
      {heading}
      <div role="status" className={waiting || changed ? "workspace-notice" : undefined}>
        {changed && <p>{mine.own_plan === "free" ? "Your plan is now Free." : `Thank you! You are now on ${nameOf(mine.own_plan)}.`}</p>}
        {waiting && <p>Finish the payment in your browser. Your new plan shows here within a minute or so.</p>}
      </div>
      {mine ? <CurrentPlan mine={mine} name={nameOf(mine.plan)} /> : (
        <section className="panel desk-row">
          <div>
            <h2>{data.account.state === "expired" ? "This Mac was disconnected from your account" : "Not signed in"}</h2>
            <p>Sign in to see your plan{anyOnSale ? " or choose a new one" : ""}.</p>
          </div>
          <button className="button button-primary" type="button" onClick={() => tellApp("sign-in")}>Sign in with your browser</button>
        </section>
      )}
      {canChoose && (
        <>
          <div className="desk-cards">
            {paid.map((plan) => (
              <section className="panel" key={plan.id} aria-labelledby={`desk-${plan.id}`}>
                <h2 id={`desk-${plan.id}`}>{plan.name}</h2>
                <strong className="desk-price">{priceLabel(plan, rupees)}</strong>
                <p>{count(plan.monthly_tokens)} API tokens a month{plan.seats > 1 ? `, shared by up to ${plan.seats} people` : ""}.</p>
                {!plan.on_sale ? <span className="hint">Coming soon</span> : mine && (
                  <a className={`button ${plan.id === "pro" ? "button-primary" : "button-secondary"}`} href={planPage(plan.id)}
                    target="_blank" rel="noreferrer" onClick={() => setBefore(mine.own_plan)}>Choose {plan.name}</a>
                )}
              </section>
            ))}
          </div>
          <p className="hint">{anyOnSale
            ? "You pay on toksnip.com in your browser, signed in with the same account as here. Your billing country sets the price: rupees in India, US dollars elsewhere. Plans renew monthly until you cancel."
            : "Paid plans are not on sale yet. Your billing country will set the price: rupees in India, US dollars elsewhere."}</p>
        </>
      )}
    </>
  );
}

export function Settings() {
  const { data: stored, error, reload } = useLocal("/settings");
  // A switch moves at once; the next read from the Mac confirms it or puts it back.
  const [pending, setPending] = useState({});
  useEffect(() => setPending({}), [stored]);
  const data = stored && { ...stored, ...pending };
  const [clearing, setClearing] = useState("");
  const [problem, setProblem] = useState("");

  async function send(path, options) {
    setProblem("");
    try {
      await local(path, options);
      tellApp("stats-changed");
      return true;
    } catch (issue) {
      setProblem(issue.message);
      return false;
    } finally {
      reload();
    }
  }
  function change(body) {
    setPending((previous) => ({ ...previous, ...body }));
    send("/settings", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  }

  return (
    <>
      <Heading title="Settings">Toksnip for Mac</Heading>
      <AccountRow />
      {error && <Problem message={error} reload={reload} />}
      {problem && !error && <p className="error" role="alert">{problem}</p>}
      {data && (
        <section className="panel desk-switches">
          <Switch title="Keep stats on this Mac" on={data.enabled} disabled={data.locked} onChange={(enabled) => change({ enabled })}>
            {data.locked ? "Turned off by the TOKSNIP_STATS setting in your environment."
              : "Counts only, never your text. Turn it off and nothing new is recorded."}
          </Switch>
          {data.sharing && (
            <p className="hint">Sharing is on: Toksnip receives daily totals from this Mac, including this app’s, but never your text.
              To stop, run <code>uvx toksnip@latest share off</code> in Terminal.</p>
          )}
          <Switch title="Show today’s total in the menu bar" on={data.menu_bar} onChange={(menu_bar) => change({ menu_bar })}>
            A small number beside the scissors icon.
          </Switch>
        </section>
      )}
      <section className="panel desk-row">
        <div>
          <h2>Clear stats from this Mac</h2>
          <p role="status">{clearing === "done" ? "Cleared. New compressions count from zero."
            : clearing === "ask" ? `This deletes every count on this Mac. It cannot be undone.${data?.sharing ? " Totals you already shared stay with Toksnip." : ""}`
              : "Deletes every count on this Mac. Your settings and your account’s stats stay."}</p>
        </div>
        {clearing === "ask" ? (
          <div className="desk-buttons">
            <button className="button button-secondary" type="button" autoFocus onClick={() => setClearing("")}>Keep them</button>
            <button className="button button-primary" type="button"
              onClick={async () => setClearing(await send("/stats", { method: "DELETE" }) ? "done" : "")}>Delete all</button>
          </div>
        ) : <button className="button button-secondary" type="button" onClick={() => setClearing("ask")}>Clear stats</button>}
      </section>
      <p className="hint">To change the shortcut, click the scissors icon in the menu bar and choose Change Shortcut.</p>
    </>
  );
}

export default function DesktopStats({ path, navigate }) {
  return (
    <div className="desk">
      {path === "/activity" ? <Runs /> : path === "/plan" ? <Plan /> : path === "/settings" ? <Settings /> : <Stats navigate={navigate} />}
    </div>
  );
}
