import { track } from "./analytics.js";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { useAuth } from "./AuthContext.jsx";
import { API_URL, friendlyError } from "./api.js";
import { EXAMPLES } from "./examples.js";
import { samples } from "./HomeSavings.jsx";
import CompressionOutput, { Edits, LogLines, showKeyLine } from "./CompressionOutput.jsx";
import CopyButton from "./CopyButton.jsx";
import { extraRoom } from "./room.js";
import NextStep from "./NextStep.jsx";
import { errorCheckText, nextStep } from "./nextStep.js";
import "./Playground.css";

function ReviewNotes({ result, text }) {
  if (!result) return null;
  const route = result.auto?.route;
  const checked = errorCheckText(result);
  return (
    <div className="play-review" role="status">
      {checked && <p><strong>{checked}</strong> Counted by comparing the output with your text.</p>}
      {result.auto?.question?.detected && <p>Question found in your text: <q>{result.auto.question.text}</q></p>}
      {route === "logs" && <p>Check identifiers and timings in grouped lines.</p>}
      {route === "query" && <p>Whole sentences were removed. Review the changes before using this answer context.</p>}
      {result.auto && !result.count.saved && !nextStep(text, result) && <p>{result.auto.reason}</p>}
      {result.warnings?.map((warning, i) => <p key={i}>{warning.message}</p>)}
      {!!result.lost?.length && <p>Check removed details including {result.lost.slice(0, 5).map(item => item.token).join(", ")}.</p>}
    </div>
  );
}

export default function Playground({ sampleId, select, navigate, openDraft, draft, setDraft }) {
  const request = useRef(null);
  const editor = useRef(null);
  const columns = useRef(null);
  const [picked, setPicked] = useState(false);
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
  const room = count ? extraRoom(count.before, count.after) : "";
  useEffect(() => () => request.current?.abort(), []);
  useLayoutEffect(() => {
    if (sampleId === "logs") showKeyLine(columns.current.querySelector(".play-text"));
  }, [sampleId]);

  function findInLog(index) {
    columns.current.querySelectorAll(".play-text").forEach(region => showKeyLine(region, index));
  }

  function choose(id) {
    select(id);
    setPicked(true);
    if (id === "draft") requestAnimationFrame(() => editor.current?.focus({ preventScroll: true }));
  }

  function editDraft() {
    if (draft.text.trim()) return openDraft(draft.text);
    setError("");
    setDraft({ text: EXAMPLES.find(example => example.id === "prompt").text, result: null });
    editor.current?.focus({ preventScroll: true });
  }

  async function compress(query = "") {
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
        body: JSON.stringify({ text: draft.text, query, method: "auto", level: "medium", tokenizers: ["gpt-4o"] }),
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
      track("compress", { method: "auto", level: "medium", route: body.auto?.route, saved: count.saved_pct,
        warned: body.warnings?.length ? "yes" : "no", signed_in: body.receipt ? "yes" : "no" });
    } catch (issue) {
      setError(controller.signal.aborted ? friendlyError(null, 504) : friendlyError(issue));
    } finally {
      clearTimeout(timeout);
      request.current = null;
      setPending(false);
    }
  }

  return (
    <section id="playground" aria-label="Compression playground" className="play site-width" data-sample={sampleId}>
      <div className="play-signal" aria-hidden="true" />
      <div className="play-toolbar">
        <div role="group" aria-label="Choose text to compress" className="play-tabs">
          {samples.map(s => (
            <button key={s.id} onClick={() => choose(s.id)} aria-pressed={sampleId === s.id}>
              {{ prompt: "Prompt", logs: "Server log", document: "Document", draft: "Your text" }[s.id]}
            </button>
          ))}
        </div>
        {own ? (
          <button type="button" className="play-open" onClick={editDraft}>
            {draft.text.trim() ? "Open full editor" : "Load a sample prompt"}
          </button>
        ) : (
          <a className="play-open" href={"/compress?example=" + sampleId} onClick={navigate}>
            Open full editor
          </a>
        )}
      </div>
      <div className="play-columns" ref={columns}>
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
              {sample.parts ? <Edits parts={sample.parts} /> : sampleId === "logs" ? <LogLines text={input.text} /> : input.text}
            </div>
          )}
        </div>
        <CompressionOutput key={sampleId + Boolean(result)} sample={sample} input={input?.text}
          result={result} showEdits={showEdits} pending={pending} play={picked} />
      </div>
      {sampleId === "logs" && (
        <div className="play-findings">
          <span>Kept in this sample</span>
          <button type="button" onClick={() => findInLog(0)}>2,384 ms slow query</button>
          <button type="button" onClick={() => findInLog(1)}>502 payment timeout</button>
          <a href="/log-compressor#compare-log" onClick={navigate}>Inspect the log</a>
        </div>
      )}
      {own && <ReviewNotes result={result} text={draft.text} />}
      {own && result && <NextStep text={draft.text} result={result} ask={compress} pending={pending}
        showSample={event => { event.preventDefault(); choose("logs"); }} />}
      {own && error && <p className="play-error" role="alert">{error}</p>}
      <div className="play-footer">
        <span id="play-note" role="status">
          {own ? pending ? "Compressing your text…" : result
            ? `${count.before.toLocaleString()} to ${count.after.toLocaleString()} tokens${room && `, ${room} for this text`}. Auto with the GPT-4o tokenizer.`
            : "Remove secrets first. Pressing Compress sends this text to the Toksnip API."
            : `${sample.method === "rules" ? "Rule-based cleanup" : "Auto at Medium"}${room && `, ${room} for this text`}. GPT-4o tokenizer.`}
        </span>
        <div>
          {result && <button className="play-open" aria-pressed={showEdits} onClick={() => setShowEdits(!showEdits)}>{showEdits ? "Show output" : "View changes"}</button>}
          {output && <CopyButton key={sampleId} text={output} />}
          {!own && <button className="button button-primary" onClick={() => choose("draft")}>Try your text</button>}
          {own && !result && <button className="button button-primary" onClick={() => compress()} disabled={pending || !draft.text.trim()}>Compress</button>}
          {result && <a className="button button-primary" href="#savings">Monthly estimate</a>}
        </div>
      </div>
    </section>
  );
}
