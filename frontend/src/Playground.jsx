import { useEffect, useRef, useState } from "react";
import { useAuth } from "./AuthContext.jsx";
import { API_URL, friendlyError } from "./api.js";
import { EXAMPLES } from "./examples.js";
import { samples } from "./HomeSavings.jsx";
import CopyButton from "./CopyButton.jsx";
import "./Playground.css";

function Edits({ parts }) {
  return parts.map((part, i) => {
    const Tag = part.removed || part.kind === "removed" ? "del" : part.kind === "added" ? "ins" : "span";
    return <Tag key={i}>{part.text}</Tag>;
  });
}

function ReviewNotes({ result }) {
  if (!result) return null;
  const route = result.auto?.route;
  return (
    <div className="play-review" role="status">
      {route === "logs" && <p>Check identifiers and timings in grouped lines.</p>}
      {route === "query" && <p>Whole sentences were removed. Review the changes before using this answer context.</p>}
      {result.auto && !result.count.saved && <p>{result.auto.reason}</p>}
      {result.warnings?.map((warning, i) => <p key={i}>{warning.message}</p>)}
      {!!result.lost?.length && <p>Check removed details including {result.lost.slice(0, 5).map(item => item.token).join(", ")}.</p>}
    </div>
  );
}

export default function Playground({ sampleId, select, navigate, openDraft, draft, setDraft }) {
  const request = useRef(null);
  const editor = useRef(null);
  const { optionalToken } = useAuth();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [showEdits, setShowEdits] = useState(false);
  const own = sampleId === "draft";
  const sample = samples.find(s => s.id === sampleId);
  const input = EXAMPLES.find(s => s.id === sampleId);
  const result = own ? draft.result : null;
  const output = own ? result?.compressed : sample.compressed;
  const count = own ? result?.count : sample;
  const saved = count && count.before - count.after;
  const percentage = count?.before ? Math.abs(100 * saved / count.before).toFixed(1) : "0";
  useEffect(() => () => request.current?.abort(), []);

  function choose(id) {
    select(id);
    if (id === "draft") requestAnimationFrame(() => editor.current?.focus({ preventScroll: true }));
  }

  async function compress() {
    if (!draft.text.trim() || request.current) return;
    const controller = new AbortController();
    request.current = controller;
    setPending(true);
    setShowEdits(false);
    setError("");
    const timeout = setTimeout(() => controller.abort(), 60000);
    try {
      const token = await optionalToken();
      const response = await fetch(API_URL + "/compress", {
        method: "POST",
        signal: controller.signal,
        headers: { "Content-Type": "application/json", ...(token ? { Authorization: "Bearer " + token } : {}) },
        body: JSON.stringify({ text: draft.text, method: "auto", level: "medium", tokenizers: ["gpt-4o"] }),
      });
      if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        const detail = typeof body.detail === "string" ? new Error(body.detail) : null;
        throw new Error(friendlyError(detail, response.status));
      }
      const body = await response.json();
      const count = body.tokens?.["gpt-4o"];
      if (!count) throw new Error("The GPT-4o tokenizer is unavailable. Try another counter in the full editor.");
      setDraft({ text: draft.text, result: { ...body, count } });
    } catch (issue) {
      setError(controller.signal.aborted ? friendlyError(null, 504) : friendlyError(issue));
    } finally {
      clearTimeout(timeout);
      request.current = null;
      setPending(false);
    }
  }

  return (
    <section id="playground" aria-label="Compression playground" className="play site-width">
      <div className="play-toolbar">
        <div role="group" aria-label="Choose text to compress" className="play-tabs">
          {samples.map(s => (
            <button key={s.id} onClick={() => choose(s.id)} aria-pressed={sampleId === s.id}>
              {{ prompt: "Prompt", logs: "Server log", document: "Document", draft: "Your text" }[s.id]}
            </button>
          ))}
        </div>
        {own && draft.text.trim()
          ? <button className="play-open" onClick={() => openDraft(draft.text)}>Open full editor <span>↗</span></button>
          : <a className="play-open" href={own ? "/compress" : "/compress?example=" + sampleId} onClick={navigate}>Open full editor <span>↗</span></a>}
      </div>
      <div className="play-columns">
        <div>
          <div className="play-label">
            <span>Original</span>
            {count && <strong>{count.before.toLocaleString()} tokens</strong>}
          </div>
          {own ? (
            <textarea id="play-input" ref={editor} value={draft.text} readOnly={pending} spellCheck={false}
              aria-label="Text to compress" aria-describedby="play-note"
              placeholder="Paste a prompt, log or document here…"
              onChange={event => { setError(""); setDraft({ text: event.target.value, result: null }); }} />
          ) : (
            <div className="play-text" key={sampleId} tabIndex={0} role="region" aria-label="Original example">
              {sample.parts ? <Edits parts={sample.parts} /> : input.text}
            </div>
          )}
        </div>
        <div>
          <div className="play-label">
            <span>{result && showEdits ? "Changes" : "Compressed"}</span>
            {count && <strong>{count.after.toLocaleString()} tokens</strong>}
            {count && <b>{saved === 0 ? "Unchanged" : percentage + (saved > 0 ? "% saved" : "% added")}</b>}
          </div>
          <div className="play-text" key={sampleId + showEdits + (output !== undefined)} tabIndex={0} role="region" aria-label="Compression output">
            {result && showEdits ? <Edits parts={result.segments} /> : output === undefined
              ? <span className="play-empty">{pending ? "Compressing…" : "Your result and token savings will appear here."}</span>
              : output || "All text removed."}
          </div>
          {count && <div className="play-track" aria-hidden="true"><span style={{transform: `scaleX(${Math.abs(saved) / Math.max(1, count.before, count.after)})`}}/></div>}
        </div>
      </div>
      {own && <ReviewNotes result={result} />}
      {own && error && <p className="play-error" role="alert">{error}</p>}
      <div className="play-footer">
        <span id="play-note" role="status">
          {own ? pending ? "Compressing your text…" : result
            ? `${count.before.toLocaleString()} → ${count.after.toLocaleString()} tokens · Auto · GPT-4o tokenizer`
            : "Auto · GPT-4o tokenizer. Your text goes to Toksnip when you press Compress."
            : `Sample · ${sample.method === "rules" ? "Rule-based cleanup" : "Auto · Medium"} · GPT-4o tokenizer`}
        </span>
        <div>
          {result && <button className="play-open" aria-pressed={showEdits} onClick={() => setShowEdits(!showEdits)}>{showEdits ? "Show output" : "View changes"}</button>}
          {output && <CopyButton key={sampleId} text={output} />}
          {!own && <button className="button button-primary" onClick={() => choose("draft")}>Try your text <span aria-hidden="true">→</span></button>}
          {own && !result && <button className="button button-primary" onClick={compress} disabled={pending || !draft.text.trim()}>Compress</button>}
          {result && <a className="button button-primary" href="#savings">Monthly estimate ↓</a>}
        </div>
      </div>
    </section>
  );
}
