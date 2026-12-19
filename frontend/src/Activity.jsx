import { useState } from "react";
import "./Activity.css";

const date = new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric", timeZone: "UTC" });
const label = day => date.format(new Date(day + "T00:00:00Z"));
const difference = row => row.tokens_before - row.tokens_after;

export default function Activity({ data, navigate }) {
  const [selected, setSelected] = useState(null);
  const rows = data.by_day;
  if (!rows.length) {
    return (
      <div className="activity-empty">
        <div>
          <h3>No runs in this period</h3>
          <p>Compress a prompt while signed in to see the original and final token counts here.</p>
        </div>
        <a className="button button-primary" href="/compress?example=prompt" onClick={navigate}>Try a prompt →</a>
      </div>
    );
  }
  const current = Math.min(selected ?? rows.length - 1, rows.length - 1);
  const row = rows[current];
  const peak = Math.max(1, ...rows.map(r => Math.abs(difference(r))));
  const value = Math.abs(difference(row)).toLocaleString();
  const unit = difference(row) < 0 ? "tokens added" : "tokens saved";
  const summary = `${label(row.day)}, ${value} ${unit}, ${row.requests} ${row.requests === 1 ? "run" : "runs"}`;
  return (
    <div className="activity">
      <div className="activity-head">
        <h3>Daily token savings</h3>
        <span>{rows.length} active {rows.length === 1 ? "day" : "days"}</span>
      </div>
      <div className="activity-plot">
        <div className="activity-bars" aria-hidden="true">
          {rows.map((item, index) => (
            <div key={item.day} className={current === index ? "is-current" : ""}>
              <span className={difference(item) < 0 ? "is-added" : ""}
                style={{ height: 100 * Math.abs(difference(item)) / peak + "%" }} />
            </div>
          ))}
        </div>
        {rows.length > 1 && (
          <input type="range" min="0" max={rows.length - 1} value={current}
            aria-label="Inspect an active day" aria-valuetext={summary}
            onChange={event => setSelected(event.target.valueAsNumber)}
            onPointerMove={event => {
              if (event.pointerType !== "mouse" || event.buttons) return;
              const { left, width } = event.currentTarget.getBoundingClientRect();
              setSelected(Math.max(0, Math.floor((event.clientX - left) * rows.length / width)));
            }} />
        )}
      </div>
      <div className="activity-axis">
        <span>{label(rows[0].day)}</span>
        {rows.length > 1 && <span>{label(rows.at(-1).day)}</span>}
      </div>
      <div className="activity-reading">
        <strong>{summary}</strong>
        <span>{row.tokens_before.toLocaleString()} → {row.tokens_after.toLocaleString()} tokens</span>
      </div>
      {rows.some(item => difference(item) < 0) && <p>Striped bars show days when compression added tokens.</p>}
    </div>
  );
}
