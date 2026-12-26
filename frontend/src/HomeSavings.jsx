import { useRef, useState } from "react";
import { promptExample } from "./promptExample.js";
import useEntrance from "./useEntrance.js";
import outputs from "./sampleOutputs.json";
import { extraRoom } from "./room.js";
import "./HomeSavings.css";

// Recorded with o200k_base. Selecting a sample never submits the draft.
export const samples = [
  { id: "logs", file: "orders.log", action: "Try this log", ...outputs.logs },
  { ...promptExample, file: "review.txt", action: "Try this prompt" },
  { id: "document", file: "office-policy.txt", action: "Try this document", ...outputs.document },
  { id: "draft", file: "Your text", action: "Back to your result" },
];

const format = new Intl.NumberFormat("en-US");
const volumes = [1, 100, 1000, 10000];

function Receipt({ sample, calls }) {
  const saved = sample.before - sample.after;
  const room = extraRoom(sample.before, sample.after);
  const percent = sample.before ? Math.abs(100 * saved / sample.before).toFixed(1) : "0";
  const total = format.format(Math.abs(saved) * calls);

  return (
    <div className="receipt-feed">
      <div className="receipt-roll">
        <div className="token-receipt">
          <div className="receipt-heading">
            <img src="/mark.svg" width="24" height="24" alt="" />
            Token receipt
            <span>{sample.file}</span>
          </div>
          <dl className="receipt-lines">
            <div><dt>Original</dt><dd>{format.format(sample.before)}</dd></div>
            <div><dt>Compressed</dt><dd>{format.format(sample.after)}</dd></div>
            <div><dt>{saved < 0 ? "Added" : "Saved"} per call</dt><dd>{format.format(Math.abs(saved))} ({percent}%)</dd></div>
            {room && <div><dt>In a usage limit</dt><dd>{room}</dd></div>}
            <div><dt>Calls per month</dt><dd>{format.format(calls)}</dd></div>
          </dl>
          <output aria-live="polite" aria-atomic="true">
            <strong style={{ "--digits": total.length }}>{total}</strong>
            <span>{saved < 0 ? "extra" : "fewer"} input tokens per month</span>
          </output>
          <p>Estimate for {format.format(calls)} {calls === 1 ? "call" : "calls"} using this exact input. Counted with the GPT-4o tokenizer after {sample.method === "rules" ? "rule-based cleanup" : "Auto at Medium"}.</p>
        </div>
        <div className="receipt-offcut" aria-hidden="true">
          <del>INFO api-7 GET /v1/orders 200 in 38ms<br />DEBUG api-7 cache hit orders:list<br />INFO api-7 GET /v1/orders 200 in 39ms</del>
          <span>{format.format(saved)} {saved === 1 ? "token" : "tokens"} removed</span>
        </div>
        <div className="receipt-blade" aria-hidden="true" />
      </div>
    </div>
  );
}

export default function SavingsPreview({ navigate, result, sampleId }) {
  const [calls, setCalls] = useState(1000);
  const section = useRef(null);
  const [paper, phase] = useEntrance(0.5, section);
  const selected = samples.find(sample => sample.id === sampleId);
  const draft = sampleId === "draft" && Boolean(result);
  const sample = draft ? { ...selected, ...result.count }
    : sampleId === "draft" ? samples[0] : selected;

  return (
    <section id="savings" ref={section} className="savings-preview site-width" aria-labelledby="savings-title">
      <div className="savings-layout">
        <div className="savings-pitch">
          <h2 id="savings-title">See what one cut saves.</h2>
          <p>The text you picked above, multiplied by how often you send it.</p>
          <span id="volume-label">Calls per month</span>
          <div className="receipt-volumes" role="group" aria-labelledby="volume-label">
            {volumes.map(volume => (
              <button key={volume} type="button" aria-pressed={volume === calls}
                onClick={() => setCalls(volume)}>{format.format(volume)}</button>
            ))}
          </div>
          <a href={draft ? "#playground" : `/compress?example=${sample.id}`} onClick={draft ? undefined : navigate}>
            {sample.action}
          </a>
        </div>
        <div className="receipt-printer" ref={paper} data-motion={phase} data-cut={sample.before > sample.after}>
          <Receipt sample={sample} calls={calls} />
        </div>
      </div>
    </section>
  );
}
