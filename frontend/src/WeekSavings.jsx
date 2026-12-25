import { useEffect, useState } from "react";
import { useAuth } from "./AuthContext.jsx";
import "./WeekSavings.css";

const number = value => Math.abs(value).toLocaleString();
const compact = new Intl.NumberFormat(undefined, { notation: "compact", maximumFractionDigits: 1 });
const format = (day, options) => new Intl.DateTimeFormat(undefined, { ...options, timeZone: "UTC" }).format(new Date(`${day}T00:00:00Z`));
const runs = count => `${count.toLocaleString()} ${count === 1 ? "run" : "runs"}`;
const unit = saved => (saved < 0 ? "tokens added" : "tokens saved");
const SOURCES = { web: "Website", api: "API keys" };

function weekDays(start) {
  const monday = new Date(`${start}T00:00:00Z`).getTime();
  return Array.from({ length: 7 }, (_, i) => new Date(monday + i * 86_400_000).toISOString().slice(0, 10));
}

function lastWeekLine({ requests, tokens_saved }) {
  if (!requests) return "Nothing was counted last week.";
  return `All of last week: ${number(tokens_saved)} ${unit(tokens_saved)}.`;
}

function Bars({ data }) {
  const byDay = Object.fromEntries(data.by_day.map(row => [row.day, row]));
  const peak = Math.max(1, ...data.by_day.map(row => Math.abs(row.tokens_saved)));
  return (
    <ol className="week-bars" aria-label="Tokens saved each day">
      {weekDays(data.week_start).map(day => {
        const row = byDay[day];
        const saved = row?.tokens_saved || 0;
        const reading = !row ? "still to come"
          : row.requests ? `${number(saved)} ${unit(saved)}, ${runs(row.requests)}` : "no runs";
        return (
          <li key={day} className={day === data.today ? "is-today" : ""} title={`${format(day, { weekday: "long", month: "short", day: "numeric" })}: ${reading}`}>
            <span className="week-sr">{format(day, { weekday: "long" })}: {reading}</span>
            <span className="week-plot" aria-hidden="true">
              {row?.requests > 0 && <small>{compact.format(saved)}</small>}
              <i className={saved < 0 ? "is-added" : ""} style={{ height: `${75 * Math.abs(saved) / peak}%` }} />
            </span>
            <span className="week-day" aria-hidden="true">{format(day, { weekday: "short" })}</span>
          </li>
        );
      })}
    </ol>
  );
}

// Tokens saved since Monday, in the reader's own time zone. Counts only what the server sees.
export default function WeekSavings({ navigate }) {
  const { apiFetch } = useAuth();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let live = true;
    const zone = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
    apiFetch(`/account/usage/week?tz=${encodeURIComponent(zone)}`)
      .then((response) => {
        if (!response.ok) throw new Error("Could not load this week's count. Reload the page to try again.");
        return response.json();
      })
      .then((body) => live && setData(body))
      .catch((issue) => live && setError(issue.message));
    return () => { live = false; };
  }, [apiFetch]);

  const week = data?.this_week;
  const share = week?.tokens_before ? Number((100 * Math.abs(week.tokens_saved) / week.tokens_before).toFixed(1)) : 0;

  return (
    <section className="panel account-savings week" aria-labelledby="week-title">
      <div className="account-section-heading">
        <div>
          <h2 id="week-title">{week?.tokens_saved < 0 ? "Tokens added this week" : "Tokens saved this week"}</h2>
          <p>Website runs while signed in, plus API key calls{data ? `, since ${format(data.week_start, { weekday: "long", month: "short", day: "numeric" })}${data.timezone === "UTC" ? " (UTC)" : ""}` : ""}.</p>
        </div>
      </div>
      {error && <p className="account-error" role="alert">{error}</p>}
      {!data && !error && <div className="account-usage-load" role="status">Loading this week…</div>}
      {data && (
        week.requests === 0 ? (
          <div className="activity-empty">
            <div>
              <h3>Nothing counted yet this week</h3>
              <p>{lastWeekLine(data.last_week)} Compress something while signed in to start this week's count.</p>
            </div>
            <a className="button button-primary" href="/compress?example=logs" onClick={navigate}>Try a log →</a>
          </div>
        ) : (
          <div className="week-body">
            <div className="week-total">
              <strong>{number(week.tokens_saved)}</strong>
              <p>{share}% {week.tokens_saved < 0 ? "longer" : "shorter"} across {runs(week.requests)}. {lastWeekLine(data.last_week)}</p>
              <dl>
                {data.by_source.map(row => (
                  <div key={row.source}>
                    <dt>{SOURCES[row.source]}</dt>
                    <dd>{row.requests ? `${number(row.tokens_saved)}${row.tokens_saved < 0 ? " added" : ""}` : "No runs"}</dd>
                  </div>
                ))}
              </dl>
            </div>
            <Bars data={data} />
          </div>
        )
      )}
      <div className="week-notes">
        <p><strong>Not counted here:</strong> Claude Code, Codex, Cursor and anything else that runs Toksnip on your own computer. That use reaches us only if you share it, and then it has <a href="#computers-title">its own section</a>.</p>
        <p><strong>Will my bill go down?</strong> This counts the tokens Toksnip cut, not what you were charged. It affects a pay-per-token bill only when you send the shorter text to the model. To check, compare input tokens on your AI provider's usage page.</p>
      </div>
    </section>
  );
}
