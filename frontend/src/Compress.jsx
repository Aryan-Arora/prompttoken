import { useEffect, useRef, useState } from "react";
import { API_URL, DEFAULT_TOKENIZERS, MODEL_METHODS_AVAILABLE, THIS_BUILD, friendlyError, shortTokenizerName } from "./api.js";
import ToolIntro from "./ToolIntro.jsx";
import SaveRunButton from "./SaveRunButton.jsx";
import { useAuth } from "./AuthContext.jsx";
import { ACCEPTED_FILES, readDocument } from "./readFile.js";
import { fileType, track } from "./analytics.js";
import { EXAMPLES, LOG_EXAMPLE, STARTER_TEXT } from "./examples.js";
import { extraRoom } from "./room.js";
import FirstRunTip from "./FirstRunTip.jsx";
import NextStep from "./NextStep.jsx";
import { errorCheckText, nextStep } from "./nextStep.js";
import "./Compress.css";

const METHODS = {
  auto: {
    label: "Auto",
    description: "Detects logs, questions and rules automatically.",
    optionalQuery: true,
  },
  rules: {
    label: "Rule-based cleanup",
    description: "Remove filler, duplicate sentences, and excess whitespace.",
  },
  logs: {
    label: "Log compaction",
    description: "Collapse repeated log lines. Review changing values.",
  },
  lm: {
    label: "DistilGPT-2 word pruning",
    description: "Remove words the model scores as less informative.",
    modelBacked: true,
  },
  query: {
    label: "Query-aware sentences",
    description: "Keep sentences with the most vocabulary overlap with your question.",
    needsQuery: true,
  },
  question_lm: {
    label: "Question-conditioned Qwen",
    description: "Score words with your question as context and keep detected risky terms.",
    needsQuery: true,
    modelBacked: true,
  },
  hybrid: {
    label: "Hybrid",
    description: "Select relevant sentences first, then prune words using question-conditioned Qwen.",
    needsQuery: true,
    modelBacked: true,
  },
};

const DEFAULT_COUNTERS = {
  "gpt-4o": "OpenAI GPT-4o / GPT-5",
  "gpt-3.5-4": "OpenAI GPT-3.5 / GPT-4",
  llama: "TinyLlama",
};
const ROUTES = {
  query: "relevant sentences",
  lm: "light word pruning",
  rules: "rule-based cleanup",
  logs: "log compaction",
  code: "code-safe cleanup",
  skip: "no compression",
};
const TIMEOUT_MS = 60_000;
const STRENGTHS = { light: "Light", medium: "Medium", aggressive: "Aggressive" };

function preview(text) {
  const singleLine = text.replace(/\s+/g, " ").trim();
  return singleLine.length > 36 ? singleLine.slice(0, 35) + "…" : singleLine || "Whitespace";
}

function codePointOffset(text, offset) {
  return Array.from(text.slice(0, offset)).length;
}

function Results({ result, labels, originalText, method, ask, navigate }) {
  const [copyStatus, setCopyStatus] = useState("");
  const [view, setView] = useState("text"); // phones show the text or the changes, wide screens both
  const hasLocks = result.protected.total > 0;
  const auto = result.auto;
  const isLog = method === "logs" || auto?.route === "logs";
  // Sentence selection drops whole unrelated sentences, so the names, numbers and negations in them go
  // with their sentence; the API does not warn about them, and the removed sentences are shown instead.
  const sentenceRoute = method === "query" || auto?.route === "query";
  const lostShown = sentenceRoute ? [] : result.lost;
  const dropped = lostShown.length;
  const roomier = Object.values(result.tokens).some(({ before, after }) => extraRoom(before, after));
  const suggestion = nextStep(originalText, result);
  const lostErrors = result.error_check && result.error_check.kept < result.error_check.found;
  const warnings = (result.warnings || []).filter((w) => w.code !== "risky_items_removed");
  const count = result.tokens["gpt-4o"] || Object.values(result.tokens)[0];
  const locksBroken = hasLocks && result.protected.intact !== result.protected.total;
  const check = isLog ? errorCheckText(result) || "Repeated lines were grouped."
    : sentenceRoute ? `${result.sentences_removed
      ? `${result.sentences_removed} ${result.sentences_removed === 1 ? "passage" : "passages"} removed as unrelated to your question.`
      : "Sentences unrelated to your question were removed."} Read them under Changes before you rely on this.`
    : "No risky changes detected.";

  const checkNote = isLog ? (
    <div className={`cp-risk ${lostErrors ? "cp-risk-warning" : ""}`} role="note">
      <div>
        <strong>{errorCheckText(result) || "Repeated lines were grouped"}</strong>
        <p>{result.error_check?.found > 0 && "Counted by comparing the output with your text. Messages that differ only in time, IDs or addresses count as one. "}Routine numbers can disappear when similar lines are grouped. Check IDs and timings before you copy.</p>
        <p>Logs in Loki or Datadog? <a href="/connect-logs" onClick={navigate}>Fetch them without copy and paste</a>.</p>
      </div>
    </div>
    ) : sentenceRoute ? (
    <div className="cp-risk" role="note">
      <div>
        <strong>{result.sentences_removed
          ? `${result.sentences_removed} ${result.sentences_removed === 1 ? "passage" : "passages"} removed as unrelated to your question`
          : "Sentences unrelated to your question were removed"}</strong>
        <p>Whole sentences were removed, never parts of them, and your question and any rules were kept. {auto?.ranker === "meaning" ? "" : "Sentences are matched to your question by shared words, so if your question uses different words from the text (“down” for “outage”), the answer can be dropped. "}Read what was removed under Changes before you rely on the result.</p>
      </div>
    </div>
    ) : (
    <div className={`cp-risk ${dropped ? "cp-risk-warning" : ""}`}>
    <div>
      <strong>{dropped ? `${dropped} potentially important ${dropped === 1 ? "item" : "items"} removed` : "No risky changes detected"}</strong>
      <p>The risk check looks for removed names, numbers and negations. It does not measure how well a model will answer this prompt. <a href="/benchmarks">Benchmarks</a> measure answer quality across whole datasets.</p>
      {dropped > 0 && (
        <ul>
          {lostShown.map((item, index) => (
            <li key={index}><code>{item.token}</code> {item.reason}</li>
          ))}
        </ul>
      )}
    </div>
    </div>
    );

  const download = () => {
    const blob = new Blob([result.compressed], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "toksnip-compressed.txt";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    track("copy_result", { page: "compress" });
  };

  useEffect(() => {
    if (document.activeElement?.closest(".cp-form") || document.activeElement === document.body) {
      const heading = document.getElementById("compression-results");
      heading?.focus({ preventScroll: true });
      heading?.scrollIntoView({ block: "start" });
    }
  }, []);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(result.compressed);
      setCopyStatus("Copied");
      track("copy_result", { page: "compress" });
    } catch {
      setCopyStatus("Copy failed. Select and copy the shorter text.");
    }
  };

  return (
    <section className="cp-results" aria-labelledby="compression-results">
      <div className="cp-results-heading">
        <h2 id="compression-results" tabIndex={-1}>Compression results</h2>
        <div className="cp-result-actions">
          <SaveRunButton kind="compression" originalText={originalText} result={result} title="Compression result" />
        </div>
      </div>
      <p className="cp-summary">
        {count && <strong>{count.before.toLocaleString()} → {count.after.toLocaleString()} tokens, {count.saved === 0 ? "no change" : `${Math.abs(count.saved_pct)}% ${count.saved < 0 ? "longer" : "shorter"}`}.</strong>}
        {!lostErrors && !dropped && (!warnings.length || isLog || sentenceRoute) && <span>{check}</span>}
        {hasLocks && !locksBroken && <span>Everything you protected is intact.</span>}
      </p>
      {result.unavailable_tokenizers && (
        <p className="cp-offline-note" role="note">
          Not counted with {Object.keys(result.unavailable_tokenizers).map((id) => labels[id] || id).join(", ")}: the
          word list isn't on this computer and couldn't be downloaded. Connect to the internet once to add it.
        </p>
      )}
      {suggestion && <NextStep text={originalText} result={result} ask={ask} showSample={navigate} />}
      {result.note && !suggestion && (
        <div className="cp-risk" role="note">
          <div>
            <strong>Already lean</strong>
            <p>{result.note.message}</p>
          </div>
        </div>
      )}
      {warnings.length > 0 && (
        <div className="cp-risk cp-risk-warning" role="note">
          <div>
            <strong>Check before you use this</strong>
            {warnings.map((w) => (
              <div key={w.code}>
                <p>{w.message}</p>
                {w.examples?.length > 0 && (
                  <ul className="cp-risk-examples">
                    {w.examples.map((example) => <li key={example}><code>{example}</code></li>)}
                  </ul>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
      {locksBroken && (
        <div className="cp-risk cp-risk-warning" role="note">
          <strong>{result.protected.total - result.protected.intact} of {result.protected.total} protected selections changed</strong>
        </div>
      )}
      {(lostErrors || dropped > 0) && checkNote}
      <div className="cp-view" role="group" aria-label="Show">
        <button type="button" aria-pressed={view === "text"} onClick={() => setView("text")}>Shorter text</button>
        <button type="button" aria-pressed={view === "changes"} onClick={() => setView("changes")}>Changes</button>
      </div>
      <div className="cp-output-grid" data-view={view}>
        <section className="panel cp-panel">
          <div className="cp-panel-heading">
            <h3>Shorter text</h3>
            <button
              type="button"
              className="button button-primary cp-small-button"
              disabled={!result.compressed}
              onClick={copy}
            >
              {copyStatus === "Copied" ? "Copied" : "Copy text"}
            </button>
            <button
              type="button"
              className="button button-secondary cp-small-button"
              disabled={!result.compressed}
              onClick={download}
            >
              Download
            </button>
          </div>
          <pre className="cp-output-text">{result.compressed || "The compressed prompt is empty."}</pre>
          <span className={`cp-copy-status${copyStatus === "Copied" ? " cp-screen-reader" : ""}`} role="status">
            {copyStatus}
          </span>
        </section>
        <section className="panel cp-panel">
          <div className="cp-panel-heading">
            <h3>Changes</h3>
            <div className="cp-diff-key">
              <span className="cp-removed">Removed</span>
              <span className="cp-added">Added</span>
            </div>
          </div>
          <div className="cp-output-text">
            {result.segments.map((segment, index) => {
              const Segment = segment.kind === "removed" ? "del" : segment.kind === "added" ? "ins" : "span";
              return (
                <Segment
                  key={index}
                  className={`cp-${segment.kind}${segment.risky ? " cp-segment-risk" : ""}`}
                  title={segment.lost?.length ? `Lost: ${segment.lost.map((item) => item.token).join(", ")}` : undefined}
                >
                  {segment.text}
                </Segment>
              );
            })}
          </div>
        </section>
      </div>
      <details className="cp-details">
        <summary>Details: token counts, method and checks</summary>
        <div>
          <div className="cp-stats">
            {Object.entries(result.tokens).map(([id, count]) => (
              <div key={id} className="panel cp-stat">
                <div className="cp-stat-heading">
                  <span className="cp-stat-label">{labels[id] || id}</span>
                  <strong>{Math.abs(count.saved_pct)}% {count.saved < 0 ? "added" : "saved"}</strong>
                </div>
                <dl className="cp-token-counts">
                  <div>
                    <dt>Before</dt>
                    <dd>{count.before.toLocaleString()}</dd>
                  </div>
                  <div>
                    <dt>After</dt>
                    <dd>{count.after.toLocaleString()}</dd>
                  </div>
                </dl>
                {count.saved > 0 && (
                  <div className="cp-savings-track" aria-hidden="true">
                    <div style={{ transform: `scaleX(${count.saved / count.before})` }} />
                  </div>
                )}
                <span className={count.saved > 0 ? "cp-saving" : ""}>
                  {count.saved >= 0
                    ? `${count.saved.toLocaleString()} tokens saved${extraRoom(count.before, count.after) && ` · ${extraRoom(count.before, count.after)}`}`
                    : `${(-count.saved).toLocaleString()} tokens added`}
                </span>
              </div>
            ))}
            {hasLocks && (
              <div className="panel cp-stat">
                <span className="cp-stat-label">Protected spans</span>
                <strong>{result.protected.intact}<span> / </span>{result.protected.total}</strong>
                <span className={result.protected.intact === result.protected.total ? "cp-saving" : "cp-warning"}>
                  {result.protected.intact === result.protected.total ? "All intact" : "Some spans changed"}
                </span>
              </div>
            )}
          </div>
          {roomier && (
            <p className="cp-room-note">Room is for this text in a Claude or ChatGPT usage limit. The rest of the conversation and the replies count towards the limit too.</p>
          )}
          {auto && (
            <div className="cp-risk" role="note">
              <div>
                <strong>Auto used {ROUTES[auto.route] || auto.route}</strong>
                <p>{auto.reason}</p>
                {auto.question?.detected && <p>Question found in your text: <q>{auto.question.text}</q> It was kept as written.</p>}
                {auto.ranker && <p>Sentences were ranked by {auto.ranker === "meaning" ? "meaning" : "shared words"}.</p>}
                {auto.code_locked?.total > 0 && (
                  <p>{auto.code_locked.total} {auto.code_locked.total === 1 ? "block" : "blocks"} of code kept exactly as written.</p>
                )}
                {auto.code_shrunk?.json_blocks > 0 && (
                  <p>{auto.code_shrunk.json_blocks} JSON {auto.code_shrunk.json_blocks === 1 ? "block" : "blocks"} minified: same data, without the spaces.</p>
                )}
                {auto.code_shrunk?.frames_omitted > 0 && (
                  <p>{auto.code_shrunk.frames_omitted} library {auto.code_shrunk.frames_omitted === 1 ? "frame" : "frames"} in stack traces folded. Frames from your own code and every error line are kept.</p>
                )}
                {auto.code_shrunk?.diff_lines_omitted > 0 && (
                  <p>{auto.code_shrunk.diff_lines_omitted} unchanged {auto.code_shrunk.diff_lines_omitted === 1 ? "line" : "lines"} around diff edits left out. Every added and removed line is kept.</p>
                )}
                {auto.code_shrunk?.functions_shortened > 0 && (
                  <p>{auto.code_shrunk.functions_shortened} {auto.code_shrunk.functions_shortened === 1 ? "function" : "functions"} your text does not name cut to the signature.</p>
                )}
                {auto.strength_applied === false && !["skip", "code"].includes(auto.route) && <p>Strength does not change this kind of prompt: only light pruning passed <a href="/research#prompts">our benchmark</a>.</p>}
                {auto.rules_locked.total > 0 && (
                  <p>{auto.rules_locked.total} rule {auto.rules_locked.total === 1 ? "sentence was" : "sentences were"} locked automatically.</p>
                )}
              </div>
            </div>
          )}
          {!lostErrors && !dropped && checkNote}
          <p className="cp-room-note">Took {result.latency_ms.toLocaleString()} ms.</p>
        </div>
      </details>
    </section>
  );
}

export default function Compress({ text, setText, spans, setSpans, tokenizerLabels, navigate }) {
  const labels = { ...DEFAULT_COUNTERS, ...tokenizerLabels };
  const requestRef = useRef(null);
  const editorRef = useRef(null);
  const [selection, setSelection] = useState({ start: 0, end: 0 });
  const [result, setResult] = useState(null);
  // Static HTML arrives before React can track edits. Only unlock the
  // prompt after the first render so an early paste cannot be overwritten.
  const [ready, setReady] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const { optionalToken } = useAuth();
  const [method, setMethod] = useState("auto");
  const [level, setLevel] = useState("medium");
  const [keepRisky, setKeepRisky] = useState(true);
  const [query, setQuery] = useState("");
  const [counters, setCounters] = useState(DEFAULT_TOKENIZERS);
  const [upload, setUpload] = useState({ reading: false, note: "", error: "" });
  const [dragging, setDragging] = useState(false);
  const fileRef = useRef(null);
  const uploadRef = useRef(0);
  const config = METHODS[method];
  const hasSelection = selection.end > selection.start;
  const hasSelectionLocked = spans.some(
    (span) => span.start === selection.start && span.end === selection.end
  );

  useEffect(() => () => {
    requestRef.current?.abort();
    uploadRef.current += 1;
  }, []);

  const clearResult = () => {
    setResult(null);
    setError("");
  };

  const changeText = (value, exampleId) => {
    // Keep refresh and shared links on the selected example. Never put a
    // draft, a file name or the contents of an upload in the URL.
    if (exampleId || window.location.search.includes("example=")) {
      const url = new URL(window.location.href);
      if (exampleId) url.searchParams.set("example", exampleId);
      else url.searchParams.delete("example");
      if (url.href !== window.location.href) window.history.replaceState(window.history.state, "", url);
    }
    uploadRef.current += 1; // a file still being read must not overwrite newer text
    setUpload({ reading: false, note: "", error: "" });
    setText(value);
    setSelection({ start: 0, end: 0 });
    clearResult();
  };

  const loadExample = (example, focus = true) => {
    changeText(example.text, example.id);
    setMethod(example.method ?? "auto");
    setQuery("");
    track("sample_used", { page: "compress" });
    if (focus) editorRef.current?.focus({ preventScroll: true });
  };

  useEffect(() => {
    // /compress?example=logs (linked from the home page) opens with that example loaded.
    const wanted = new URLSearchParams(window.location.search).get("example");
    const example = EXAMPLES.find((item) => item.id === wanted);
    if (example) loadExample(example, false);
    else if (text === STARTER_TEXT) setText(LOG_EXAMPLE); // nobody has typed yet
    setReady(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const loadFile = async (file) => {
    if (!file || loading) return;
    uploadRef.current += 1;
    const ticket = uploadRef.current;
    clearResult();
    setUpload({ reading: true, note: "", error: "" });
    try {
      const { text: content, kind } = await readDocument(file);
      if (ticket !== uploadRef.current) return;
      track("upload_file", { type: fileType(file.name) });
      changeText(content);
      const advice = kind === "pdf" ? " Check the text: tables and columns can come out jumbled."
        : "";
      const ask = kind === "log" ? "" : " Add a question, or end the text with one, to keep only the relevant parts.";
      setUpload({ reading: false, note: `Loaded ${file.name}.${ask}${advice}`, error: "" });
    } catch (failure) {
      if (ticket === uploadRef.current) setUpload({ reading: false, note: "", error: failure.message });
    }
  };

  const lockSelection = () => {
    if (!hasSelection || hasSelectionLocked) return;
    setSpans((previous) => [...previous, selection].sort((a, b) => a.start - b.start));
    clearResult();
  };

  function syncSelection({ currentTarget }) {
    const { selectionStart: start, selectionEnd: end } = currentTarget;
    setSelection((previous) => previous.start === start && previous.end === end ? previous : { start, end });
  }

  const changeCounter = (id) => {
    setCounters((previous) =>
      previous.includes(id) ? previous.filter((item) => item !== id) : [...previous, id]
    );
    clearResult();
  };

  const missingInput = upload.reading ? "Reading the new file…"
    : !text.trim() ? "Enter a prompt to start."
    : config.needsQuery && !query.trim() ? "Enter the question the prompt should answer."
    : !counters.length ? "Select at least one token counter."
    : "";
  const hasModel = ["lm", "question_lm", "hybrid"].includes(method);
  const canSubmit = ready && !loading && !missingInput;
  const characterCount = Array.from(text).length;
  const lineCount = text ? text.split("\n").length : 0;

  const askAbout = (question) => {
    setQuery(question);
    compress(null, question);
  };

  const compress = async (event, question = query) => {
    event?.preventDefault();
    if (!canSubmit) return;
    const request = new AbortController();
    requestRef.current = request;
    let timedOut = false;
    const timer = setTimeout(() => {
      timedOut = true;
      request.abort();
    }, TIMEOUT_MS);
    setLoading(true);
    clearResult();
    try {
      // Signed in: the token lets the backend add this compression's token counts to your Savings.
      const token = await optionalToken();
      const response = await fetch(`${API_URL}/compress`, {
        signal: request.signal,
        method: "POST",
        headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
        body: JSON.stringify({
          text,
          protected_spans: spans.map(({ start, end }) => ({
            start: codePointOffset(text, start),
            end: codePointOffset(text, end),
          })),
          tokenizers: counters,
          method,
          level,
          keep_risky: keepRisky,
          query: config.needsQuery || config.optionalQuery ? question : "",
        }),
      });
      if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        const fallback = {
          413: "This text is too large to send. Compress a shorter part of it.",
          429: "Too many requests in a short time. Wait a minute and try again.",
          504: "This took too long. Try a shorter text, or the Rule-based method.",
        }[response.status] || `Request failed (${response.status}).`;
        track("compress_failed", { method, status: response.status >= 500 && response.status !== 503 && response.status !== 504 ? "5xx" : String(response.status) });
        throw new Error(typeof body.detail === "string" ? body.detail : fallback);
      }
      const data = await response.json();
      setResult(data);
      track("compress", {
        method, level, route: data.auto?.route,
        saved: Object.values(data.tokens || {})[0]?.saved_pct,
        warned: data.warnings?.length ? "yes" : "no",
        signed_in: data.receipt ? "yes" : "no",
      });
    } catch (failure) {
      if (timedOut) {
        setError("This took longer than a minute, so it was stopped. Try a shorter text, or the Rule-based method.");
      } else if (!request.signal.aborted) {
        setError(failure instanceof TypeError || navigator.onLine === false ? friendlyError(failure) : failure.message);
      }
    } finally {
      clearTimeout(timer);
      if (!request.signal.aborted || timedOut) setLoading(false);
    }
  };

  return (
    <div className="compress-page">
      <ToolIntro title="Compress prompts and logs"
        description="Lock important text, compare token counts and review every edit."
        link="How compression works" href="#compress-guide" />
      <FirstRunTip page="compress" />
      <form className="panel cp-form" onSubmit={compress}>
        <section className="cp-form-section cp-editor" aria-labelledby="cp-prompt-heading">
          <div className="cp-panel-heading">
            <h2 id="cp-prompt-heading"><label htmlFor="compress-prompt">Original text</label></h2>
            <div className="cp-source-actions">
              <button
                className="button button-secondary cp-small-button"
                type="button"
                disabled={!ready || loading || upload.reading}
                onClick={() => fileRef.current?.click()}
              >
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M12 16V3m-5 5 5-5 5 5M4 14v5a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-5"/></svg>
                {upload.reading ? "Reading…" : "Upload file"}
              </button>
              <input
                ref={fileRef}
                type="file"
                accept={ACCEPTED_FILES}
                hidden
                onChange={(event) => {
                  loadFile(event.target.files[0]);
                  event.target.value = "";
                }}
              />
            </div>
          </div>
          <div className="cp-examples" role="group" aria-label="Try an example">
            <span className="cp-examples-label">Examples</span>
            {EXAMPLES.map((example) => (
              <button
                key={example.id}
                title={example.label}
                aria-pressed={text === example.text}
                className="button button-secondary cp-small-button"
                type="button"
                disabled={loading}
                onClick={() => loadExample(example)}
              >
                {{ prompt: "Prompt", logs: "Log", document: "Document", support: "Support" }[example.id] || example.label}
              </button>
            ))}
          </div>
          <div
            className={`cp-editor-field${dragging ? " cp-dragging" : ""}`}
            onDragOver={(event) => {
              if (!event.dataTransfer.types.includes("Files")) return;
              event.preventDefault();
              setDragging(true);
            }}
            onDragLeave={(event) => {
              if (!event.currentTarget.contains(event.relatedTarget)) setDragging(false);
            }}
            onDrop={(event) => {
              if (!event.dataTransfer.files.length) return;
              event.preventDefault();
              setDragging(false);
              loadFile(event.dataTransfer.files[0]);
            }}
          >
            <textarea
              id="compress-prompt"
              ref={editorRef}
              value={text}
              readOnly={!ready || loading}
              onChange={(event) => changeText(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) compress(event);
              }}
              onPaste={({ currentTarget }) => {
                // Pasting over an untouched example replaces it, instead of landing in the middle of it.
                const { selectionStart, selectionEnd } = currentTarget;
                if (selectionStart === selectionEnd && EXAMPLES.some((example) => example.text === text)) currentTarget.select();
              }}
              onSelect={syncSelection}
              onKeyUp={syncSelection}
              onPointerUp={syncSelection}
              placeholder="Paste a prompt or log, or drop a file here…"
              rows={6}
              spellCheck={false}
              aria-describedby="cp-editor-meta compress-lock-guide"
            />
            <div className="cp-editor-meta" id="cp-editor-meta">
              <span>{characterCount.toLocaleString()} {characterCount === 1 ? "character" : "characters"} · {lineCount.toLocaleString()} {lineCount === 1 ? "line" : "lines"}</span>
              <button className="cp-clear" type="button" disabled={!text || loading} onClick={() => {
                changeText("");
                editorRef.current?.focus();
              }}>
                Clear
              </button>
            </div>
          </div>
          <div className="cp-actions">
            <div className="cp-submit-status" id="compress-status" role="status">
              {loading && (hasModel ? "The model may need time to load on the first run." : "Compressing your prompt.")}
              {result && <a className="cp-text-link" href="#compression-results">View compression results</a>}
              {!loading && !result && (missingInput || (spans.length ? `${spans.length} protected ${spans.length === 1 ? "selection" : "selections"}` : "Ready to compress"))}
            </div>
            <div className="cp-editor-actions">
              <span className="cp-keyboard-hint" aria-hidden="true"><kbd>⌘ / Ctrl</kbd><kbd>Enter</kbd></span>
              <button
                type="submit"
                className="button button-primary"
                disabled={!canSubmit}
                aria-describedby="compress-status"
                aria-keyshortcuts="Control+Enter Meta+Enter"
              >
                {loading ? "Compressing…" : "Compress prompt"}
                {!loading && <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M5 12h14M14 7l5 5-5 5"/></svg>}
              </button>
            </div>
          </div>
          {error && <p className="cp-error" role="alert">{error}</p>}
          <p className="cp-upload-status" role="status">
            {upload.error ? <span className="cp-upload-error">{upload.error}</span>
              : upload.note || "TXT, LOG, PDF or DOCX. Only the text is sent when you compress."}
          </p>
          <div className="cp-locks">
            <div className="cp-locks-header">
              <p id="compress-lock-guide">Highlight text to protect it. Editing clears locks.</p>
              <button
                type="button"
                className="button button-secondary cp-small-button"
                disabled={loading || !hasSelection || hasSelectionLocked}
                onClick={lockSelection}
              >
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true"><rect x="4" y="10" width="16" height="12" rx="2"/><path d="M7 10V7a5 5 0 0 1 10 0v3m-5 5v3"/></svg>
                Protect selection
              </button>
            </div>
            {spans.length > 0 && (
              <ul aria-label="Protected spans">
                {spans.map((span, index) => (
                  <li key={`${span.start}-${span.end}`}>
                    <span>{preview(text.slice(span.start, span.end))}</span>
                    <button
                      type="button"
                      aria-label={`Remove protection from ${preview(text.slice(span.start, span.end))}`}
                      disabled={loading}
                      onClick={() => {
                        setSpans((previous) => previous.filter((_, position) => position !== index));
                        clearResult();
                      }}
                    >
                      ×
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>

        <fieldset className="cp-form-section cp-settings" disabled={loading} aria-labelledby="compress-settings">
          <div className="cp-panel-heading"><h2 id="compress-settings">Settings</h2></div>
          <div className="cp-controls">
            <div className="cp-field">
              <label htmlFor="compress-method">Method</label>
              <select id="compress-method" value={method} onChange={(event) => {
                setMethod(event.target.value);
                clearResult();
              }} aria-describedby="compress-method-help">
                {MODEL_METHODS_AVAILABLE ? Object.entries(METHODS).map(([id, { label }]) => (
                  <option value={id} key={id}>{label}</option>
                )) : [[`Runs in ${THIS_BUILD}`, false], ["Local only", true]].map(([group, local]) => (
                  <optgroup label={group} key={group}>
                    {Object.entries(METHODS).filter(([, { modelBacked }]) => Boolean(modelBacked) === local).map(([id, { label }]) => (
                      <option value={id} key={id} disabled={local}>{label}{local && " · local only"}</option>
                    ))}
                  </optgroup>
                ))}
              </select>
              <p id="compress-method-help" className="cp-field-help">{config.description}</p>
            </div>
            {!MODEL_METHODS_AVAILABLE && (
              <div className="cp-hosted-note" role="note">
                Methods marked “local only” need a language model that {THIS_BUILD} does not include. <a href="/docs#local-setup">Run Toksnip locally</a> to use them.
                {method === "auto" && " Without that model, Auto gives ordinary prompts rule-based cleanup only."}
              </div>
            )}
            {method !== "rules" && (
              <div className="cp-field">
                <label htmlFor="compress-strength">Strength</label>
                <select id="compress-strength" value={level} onChange={(event) => {
                  setLevel(event.target.value);
                  clearResult();
                }}>
                  {Object.entries(STRENGTHS).map(([id, label]) => (
                    <option value={id} key={id}>{label}</option>
                  ))}
                </select>
                {method === "auto" && <p className="cp-field-help">Applies to logs, code, and documents with a question.</p>}
              </div>
            )}
            {method === "lm" && (
              <label className="cp-checkbox">
                <input type="checkbox" checked={keepRisky} onChange={(event) => {
                  setKeepRisky(event.target.checked);
                  clearResult();
                }} />
                Keep detected numbers, names, negations, and constraints
              </label>
            )}
            {(config.needsQuery || config.optionalQuery) && (
              <div className="cp-field">
                <label htmlFor="compress-question">{config.optionalQuery ? "Question (optional)" : "Question"}</label>
                <input
                  id="compress-question"
                  type="text"
                  value={query}
                  onChange={(event) => {
                    setQuery(event.target.value);
                    clearResult();
                  }}
                  placeholder="Ask about this text"
                  required={config.needsQuery}
                />
                {config.optionalQuery && <p className="cp-field-help">Or put the question at the end of your text.</p>}
              </div>
            )}
            <details className="cp-counters">
              <summary>Token counters <span>{counters.length} selected</span></summary>
              <div className="cp-counter-options">
                {Object.entries(labels).map(([id, label]) => (
                  <label className="cp-checkbox" key={id}>
                    <input type="checkbox" checked={counters.includes(id)} onChange={() => changeCounter(id)} />
                    {label}
                  </label>
                ))}
              </div>
            </details>
            {counters.length > 0 && (
              <ul className="cp-selected" aria-label="Selected token counters">
                {counters.map(id => <li key={id}>{shortTokenizerName(labels[id] || id)}</li>)}
              </ul>
            )}
          </div>
        </fieldset>
      </form>
      {result && <Results result={result} labels={labels} originalText={text} method={method} ask={askAbout} navigate={navigate} />}
    </div>
  );
}
