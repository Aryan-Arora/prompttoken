import { useEffect, useState } from "react";
import { useAuth } from "./AuthContext.jsx";
import { APPS } from "./SharedComputers.jsx";
import SignInRefused from "./SignInRefused.jsx";
import ToolIntro from "./ToolIntro.jsx";
import "./Account.css";
import "./Owner.css";

const whole = value => value.toLocaleString();
const compact = new Intl.NumberFormat(undefined, { notation: "compact", maximumFractionDigits: 1 });
const date = new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric", timeZone: "UTC" });
const label = day => date.format(new Date(`${day}T00:00:00Z`));

const CHARTS = [
  ["web", "Website, signed in", "tokens saved"],
  ["api", "API", "tokens saved"],
  ["shared", "Shared from computers", "tokens saved"],
  ["signed_out_runs", "Website, signed out", "runs"],
];

function Stats({ items }) {
  return (
    <dl className="account-stats owner-stats">
      {items.map(([name, period, allTime]) => (
        <div key={name}><dt>{name}</dt><dd>{whole(period)}</dd><small>{whole(allTime)} all time</small></div>
      ))}
    </dl>
  );
}

// One series per chart, each on its own scale: the four differ too much, and mean different things.
function Daily({ rows, field, title, unit, selected, select }) {
  const row = rows[selected];
  const peak = Math.max(...rows.map(r => Math.abs(r[field])));
  const total = rows.reduce((sum, r) => sum + r[field], 0);
  return (
    <figure className="owner-chart">
      <figcaption><strong>{title}</strong><span>{label(row.day)}: {whole(row[field])} {unit}</span></figcaption>
      <div className="owner-plot">
        <span className="owner-peak" aria-hidden="true">{peak > 0 ? compact.format(peak) : "Nothing yet"}</span>
        <div className="owner-bars" aria-hidden="true">
          {rows.map((r, i) => (
            <div key={r.day} className={i === selected ? "is-current" : ""}>
              <i className={r[field] < 0 ? "is-added" : ""} style={{ height: `${peak ? 100 * Math.abs(r[field]) / peak : 0}%` }} />
            </div>
          ))}
        </div>
        <input type="range" min="0" max={rows.length - 1} value={selected}
          aria-label={`${title}, choose a day. ${whole(total)} ${unit} in this period`} aria-valuetext={`${label(row.day)}, ${whole(row[field])} ${unit}`}
          onChange={event => select(event.target.valueAsNumber)}
          onPointerMove={event => {
            if (event.pointerType !== "mouse" || event.buttons) return;
            const { left, width } = event.currentTarget.getBoundingClientRect();
            select(Math.min(rows.length - 1, Math.max(0, Math.floor((event.clientX - left) * rows.length / width))));
          }} />
      </div>
      <div className="owner-axis" aria-hidden="true"><span>{label(rows[0].day)}</span><span>{label(rows.at(-1).day)}</span></div>
    </figure>
  );
}

function Report({ data }) {
  const [selected, setSelected] = useState(data.daily.length - 1);
  const { period, all_time: all } = data;
  const { shared } = period;
  const largest = shared.tokens_saved > 0 ? Math.round(100 * shared.largest_computer / shared.tokens_saved) : 0;
  return (
    <>
      <section className="panel owner-section" aria-labelledby="owner-counted">
        <div className="account-section-heading"><div>
          <h2 id="owner-counted">Counted by Toksnip</h2>
          <p>Signed-in website runs and API calls. One person is one account.</p>
        </div></div>
        <Stats items={[
          ["People", period.counted.people, all.counted.people],
          ["Tokens saved", period.counted.tokens_saved, all.counted.tokens_saved],
          ["Runs", period.counted.runs, all.counted.runs],
        ]} />
        <div className="owner-table"><table>
          <thead><tr><th scope="col">Where</th><th scope="col">People</th><th scope="col">Runs</th><th scope="col">Tokens saved</th></tr></thead>
          <tbody>
            {[["Website", period.counted.web], ["API", period.counted.api]].map(([name, row]) => (
              <tr key={name}><th scope="row">{name}</th><td>{whole(row.people)}</td><td>{whole(row.runs)}</td><td>{whole(row.tokens_saved)}</td></tr>
            ))}
          </tbody>
        </table></div>
        <p className="account-muted">Someone who uses both is one person in the total, and one in each row. People who are signed out made another {whole(period.signed_out_runs)} {period.signed_out_runs === 1 ? "run" : "runs"} ({whole(all.signed_out_runs)} all time). Toksnip can't tell how many people that was or how many tokens they saved, and browsers with Do Not Track on are missing.</p>
      </section>

      <section className="panel owner-section" aria-labelledby="owner-shared">
        <div className="account-section-heading"><div>
          <h2 id="owner-shared">Shared from people's computers</h2>
          <p><strong>Only people who switched sharing on.</strong> Real use of Claude Code, Codex, Cursor and the Mac app is higher.</p>
        </div></div>
        <Stats items={[
          ["Computers", shared.computers, all.shared.computers],
          ["Tokens saved", shared.tokens_saved, all.shared.tokens_saved],
          ["Runs", shared.runs, all.shared.runs],
        ]} />
        {shared.by_app.length > 0 && (
          <div className="owner-table"><table>
            <thead><tr><th scope="col">App</th><th scope="col">Computers</th><th scope="col">Runs</th><th scope="col">Tokens saved</th></tr></thead>
            <tbody>
              {shared.by_app.map(row => (
                <tr key={row.app}><th scope="row">{APPS[row.app]}</th><td>{whole(row.computers)}</td><td>{whole(row.runs)}</td><td>{whole(row.tokens_saved)}</td></tr>
              ))}
            </tbody>
          </table></div>
        )}
        <p className="account-muted">These numbers come from people's computers and Toksnip can't check them, so they are never added to the total above. {shared.computers > 1 && largest > 0 && `The computer that saved the most accounts for ${largest}% of this total. `}{shared.accounts > 0 && `${whole(shared.accounts)} ${shared.accounts === 1 ? "account has" : "accounts have"} connected a computer.`}</p>
      </section>

      <section className="panel owner-section" aria-labelledby="owner-daily">
        <div className="account-section-heading"><div>
          <h2 id="owner-daily">Day by day</h2>
          <p>Each chart has its own scale. Days are in UTC.</p>
        </div></div>
        <div className="owner-charts">
          {CHARTS.map(([field, title, unit]) => (
            <Daily key={field} rows={data.daily} field={field} title={title} unit={unit} selected={selected} select={setSelected} />
          ))}
        </div>
        {data.daily.some(r => r.web < 0 || r.api < 0 || r.shared < 0) && <p className="account-muted">Striped bars are days when compression added tokens.</p>}
        <details>
          <summary>Show as a table</summary>
          <div className="owner-table"><table>
            <thead><tr><th scope="col">Day</th>{CHARTS.map(([field, title, unit]) => <th scope="col" key={field}>{title} ({unit})</th>)}</tr></thead>
            <tbody>
              {data.daily.toReversed().map(row => (
                <tr key={row.day}><th scope="row">{label(row.day)}</th>{CHARTS.map(([field]) => <td key={field}>{whole(row[field])}</td>)}</tr>
              ))}
            </tbody>
          </table></div>
        </details>
      </section>
    </>
  );
}

// The server decides who may read this: everyone but the owner gets a 404 from /owner/savings.
export default function Owner({ navigate }) {
  const { user, loading, refused, apiFetch } = useAuth();
  const [days, setDays] = useState(30);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!user) return;
    let live = true;
    setData(null);
    setError("");
    apiFetch(`/owner/savings?days=${days}`)
      .then(response => {
        if (response.status === 404) throw new Error("This account can't open this page.");
        if (!response.ok) throw new Error("Could not load the totals. Reload the page to try again.");
        return response.json();
      })
      .then(body => live && setData(body))
      .catch(issue => live && setError(issue.message));
    return () => { live = false; };
  }, [apiFetch, days, user]);

  return (
    <div className="account-page owner-page">
      <ToolIntro title="Tokens saved by everyone" description="Private. Only the owner's account can load these numbers." />
      {loading ? <div className="account-usage-load" role="status">Checking your session…</div>
        : !user ? <p>Sign in on the <a href="/account" onClick={navigate}>account page</a>, then come back here.</p>
        : refused ? <SignInRefused />
        : error ? <p className="account-error" role="alert">{error}</p>
        : (
          <>
            <label className="owner-period">Period
              <select value={days} onChange={event => setDays(Number(event.target.value))}>
                <option value={7}>Last 7 days</option><option value={30}>Last 30 days</option><option value={90}>Last 90 days</option>
              </select>
            </label>
            {data ? <Report key={data.days} data={data} /> : <div className="account-usage-load" role="status">Loading totals…</div>}
          </>
        )}
    </div>
  );
}
