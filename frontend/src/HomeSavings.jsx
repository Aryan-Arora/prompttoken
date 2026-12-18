import { useState } from "react";
import { promptExample } from "./promptExample.js";
import "./HomeSavings.css";

// Recorded with the built-in examples using o200k_base.
// Keep this a static preview. Only the compressor may submit text for processing.
export const samples = [
  {
    ...promptExample, label: "Prompts", file: "review.txt",
    title: "Shorten a code review prompt.",
    detail: "Cut the polite lead-in and sign-off. Keep the request to find race conditions, suggest a minimal fix and leave the public API unchanged.",
    action: "Try this prompt",
  },
  {
    id: "logs", label: "Server logs", file: "orders.log", before: 1812, after: 751,
    title: "Find the failed payment.",
    detail: "Fold the routine traffic in a 56-line log. Keep the slow query (2,384 ms) and the payment timeout (502) in view.",
    action: "Try this log",
  },
  {
    id: "document", label: "Documents", file: "office-policy.txt", before: 333, after: 199,
    title: "Find the reimbursement limit.",
    detail: "Ask about home office expenses. Keep the €300 allowance and 60-day deadline while trimming unrelated policy details.",
    action: "Try this document",
  },
  {
    id: "draft", label: "Your text",
    title: "Measure your own savings.",
    detail: "Paste a trace, prompt or document. Pick a tokenizer in Compress to compare counts before and after.",
  },
];

const format = new Intl.NumberFormat("en-US");
const volumes = [1, 100, 1000, 10000];

function Receipt({ sample, calls, setCalls, navigate }) {
  const saved = sample.before - sample.after;
  const percent = (100 * saved / sample.before).toFixed(1);

  return (
    <div className="token-receipt">
      <div className="receipt-heading">
        <span><img src="/mark.svg" width="22" height="22" alt="" />Token receipt</span>
        <span>{sample.file}</span>
      </div>
      <dl className="receipt-lines">
        <div><dt>Original</dt><dd>{format.format(sample.before)}</dd></div>
        <div><dt>Compressed</dt><dd>{format.format(sample.after)}</dd></div>
        <div><dt>Saved per call</dt><dd>{format.format(saved)} · {percent}%</dd></div>
      </dl>
      <div className="receipt-meter" aria-hidden="true">
        <span style={{ transform: `scaleX(${saved / sample.before})` }} />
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
          <strong>{format.format(saved * calls)}</strong>
          <span>fewer input tokens per month</span>
        </output>
        <p>Estimate for {format.format(calls)} {calls === 1 ? "call" : "calls"} using this same sample. GPT-4o tokenizer · {sample.method === "rules" ? "Rule-based cleanup" : "Auto · Medium"}.</p>
      </div>
      <a className="button" href={`/compress?example=${sample.id}`} onClick={navigate}>
        {sample.action} <span aria-hidden="true">→</span>
      </a>
    </div>
  );
}

export default function SavingsPreview({ navigate, openDraft, sampleId, onSampleChange }) {
  const selected = samples.find(sample => sample.id === sampleId);
  const [calls, setCalls] = useState(1000);
  const [text, setText] = useState("");

  return (
    <section id="savings" className="savings-preview site-width" aria-labelledby="savings-title">
      <div className="savings-pitch">
        <span className="home-kicker">Savings calculator</span>
        <h2 id="savings-title">What are you sending?</h2>
        <div className="savings-choices" role="group" aria-label="Choose an input">
          {samples.map(sample => (
            <button type="button" key={sample.id} aria-pressed={selected.id === sample.id}
              onClick={() => onSampleChange(sample.id)}>{sample.label}</button>
          ))}
        </div>
        <h3>{selected.title}</h3>
        <p>{selected.detail}</p>
      </div>
      {selected.id === "draft" ? (
        <form className="savings-draft" onSubmit={event => {
          event.preventDefault();
          if (text.trim()) openDraft(text);
        }}>
          <label htmlFor="home-draft">Paste a prompt or log</label>
          <textarea id="home-draft" rows={9} spellCheck={false} value={text}
            aria-describedby="draft-note" onChange={event => setText(event.target.value)}
            placeholder="Paste text here, then choose what to protect…"/>
          <p id="draft-note">Opening the editor keeps your draft in this tab. You decide when to send it for compression.</p>
          <button className="button button-primary" disabled={!text.trim()}>
            Open in Compress <span aria-hidden="true">→</span>
          </button>
        </form>
      ) : (
        <Receipt sample={selected} calls={calls} setCalls={setCalls} navigate={navigate} />
      )}
    </section>
  );
}
