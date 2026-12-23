import { useState } from "react";
import { promptExample } from "./promptExample.js";
import useEntrance from "./useEntrance.js";
import outputs from "./sampleOutputs.json";
import { extraRoom } from "./room.js";
import "./HomeSavings.css";

// Recorded with the built-in examples using o200k_base.
// Sample selections are static. The playground only submits on explicit request.
export const samples = [
  {
    ...promptExample, label: "Prompts", file: "review.txt",
    title: "Shorten a code review prompt.",
    detail: "Cut the polite lead-in and sign-off. Keep the request to find race conditions, suggest a minimal fix and leave the public API unchanged.",
    action: "Try this prompt",
  },
  {
    id: "logs", label: "Server logs", file: "orders.log", ...outputs.logs,
    title: "Find the failed payment.",
    detail: "Fold the routine traffic in a 56-line log. Keep the slow query (2,384 ms) and the payment timeout (502) in view.",
    action: "Try this log",
  },
  {
    id: "document", label: "Documents", file: "office-policy.txt", ...outputs.document,
    title: "Find the reimbursement limit.",
    detail: "Ask about home office expenses. Keep the €300 allowance and 60-day deadline while trimming unrelated policy details.",
    action: "Try this document",
  },
  {
    id: "draft", label: "Your text", file: "Your text", action: "Back to your result",
    title: "Measure your own savings.",
    detail: "Compress your own text in the playground, then see what you would save by repeating the same request.",
  },
];

const format = new Intl.NumberFormat("en-US");
const volumes = [1, 100, 1000, 10000];

function Receipt({ sample, calls, setCalls, navigate }) {
  const [receipt, phase] = useEntrance();
  const saved = sample.before - sample.after;
  const room = extraRoom(sample.before, sample.after);
  const percent = sample.before ? Math.abs(100 * saved / sample.before).toFixed(1) : "0";

  return (
    <div ref={receipt} className="receipt-printer" data-motion={phase}>
      <div className="token-receipt">
        <div className="receipt-heading">
          <span><img src="/mark.svg" width="22" height="22" alt="" />Token receipt</span>
          <span>{sample.file}</span>
        </div>
        <dl className="receipt-lines">
          <div><dt>Original</dt><dd>{format.format(sample.before)}</dd></div>
          <div><dt>Compressed</dt><dd>{format.format(sample.after)}</dd></div>
          <div><dt>{saved < 0 ? "Added" : "Saved"} per call</dt><dd>{format.format(Math.abs(saved))} · {percent}%</dd></div>
          {room && <div><dt>In a usage limit</dt><dd>{room}</dd></div>}
        </dl>
        <div className="receipt-meter" aria-hidden="true">
          <span style={{ transform: `scaleX(${Math.abs(saved) / Math.max(1, sample.before, sample.after)})` }} />
        </div>
        <div className="receipt-total">
          <span id="volume-label">Calls per month</span>
          <div className="receipt-volumes" role="group" aria-labelledby="volume-label">
            {volumes.map(volume => (
              <button key={volume} type="button" aria-pressed={volume === calls}
                onClick={() => setCalls(volume)}>{format.format(volume)}</button>
            ))}
          </div>
          <output aria-live="polite" aria-atomic="true">
            <strong>{format.format(Math.abs(saved) * calls)}</strong>
            <span>{saved < 0 ? "extra" : "fewer"} input tokens per month</span>
          </output>
          <p>Estimate for {format.format(calls)} {calls === 1 ? "call" : "calls"} using this exact input. GPT-4o tokenizer · {sample.method === "rules" ? "Rule-based cleanup" : "Auto · Medium"}.</p>
        </div>
        <a className="button" href={sample.id === "draft" ? "#playground" : `/compress?example=${sample.id}`} onClick={sample.id === "draft" ? undefined : navigate}>
          {sample.action} <span aria-hidden="true">→</span>
        </a>
      </div>
    </div>
  );
}

export default function SavingsPreview({ navigate, result, sampleId, onSampleChange }) {
  const selected = samples.find(sample => sample.id === sampleId);
  const [calls, setCalls] = useState(1000);
  const custom = sampleId === "draft";

  return (
    <section id="savings" className="savings-preview site-width" aria-labelledby="savings-title">
      <div className="savings-pitch">
        <span className="home-kicker">Savings calculator</span>
        <h2 id="savings-title">What could you save?</h2>
        <div className="savings-choices" role="group" aria-label="Choose an input">
          {samples.map(sample => (
            <button type="button" key={sample.id} aria-pressed={selected.id === sample.id}
              onClick={() => onSampleChange(sample.id)}>{sample.label}</button>
          ))}
        </div>
        <h3>{custom && result ? "Scale your last compression." : selected.title}</h3>
        <p>{custom && result ? "Choose how often you send this exact input. Editing it in the playground clears the estimate until you compress again." : selected.detail}</p>
      </div>
      {custom && !result ? (
        <div className="savings-draft">
          <img src="/mark.svg" width="42" height="42" alt="" />
          <h3>Get a personal estimate</h3>
          <p>Start with a prompt you send often. Your token receipt will appear here after you compress it.</p>
          <a className="button button-primary" href="#playground">Try your text ↑</a>
        </div>
      ) : (
        <Receipt sample={custom ? { ...selected, ...result.count } : selected} calls={calls} setCalls={setCalls} navigate={navigate} />
      )}
    </section>
  );
}
