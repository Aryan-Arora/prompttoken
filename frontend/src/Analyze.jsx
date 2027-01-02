import { useEffect, useRef, useState } from "react";
import ToolIntro from "./ToolIntro.jsx";
import { API_URL, DEFAULT_TOKENIZERS, friendlyError } from "./api.js";
import SaveRunButton from "./SaveRunButton.jsx";
import FirstRunTip from "./FirstRunTip.jsx";
import "./Analyze.css";
import { track } from "./analytics.js";

export const ANALYZE_SAMPLE = `Please, if you would be so kind, summarize the release notes in three bullets.

Keep version numbers exactly as written. Never include internal ticket IDs.

Release 2.4.1 improves search, fixes the export button, and adds keyboard shortcuts.`;

const TOKEN_SHADES = ["smoke", "silver", "ash"];
const LINT_LABELS = {
  whitespace: "Whitespace",
  long_number: "Long number",
  long_string: "Long string",
  emoji: "Emoji",
  non_latin: "Non-Latin text",
  filler: "Filler",
  repeated: "Repetition",
};

const formatter = new Intl.NumberFormat();

function countLabel(count, word) {
  return `${formatter.format(count)} ${word}${count === 1 ? "" : "s"}`;
}

function tokenizerName(label) {
  const parts = /^(.+?) \((.*)\)$/.exec(label);
  return parts ? [parts[1], parts[2]] : [label, ""];
}

function visible(text) {
  const excerpt = text.replace(/[^\S\n\t]/g, "·").replace(/\t/g, "⇥").replace(/\n/g, "↵");
  return excerpt.length > 64 ? `${excerpt.slice(0, 61)}…` : excerpt;
}

function TokenMap({ tokens }) {
  if (tokens.length === 0) return <p className="an-token-empty">This tokenizer returned zero tokens.</p>;

  // Several byte tokens can form one character. Show it once, with all
  // contributing IDs, instead of inventing a whitespace dot for each byte.
  const pieces = [];
  let first = 0;
  for (let index = 0; index < tokens.length; index++) {
    const { id, text } = tokens[index];
    if (!text && index + 1 < tokens.length) continue;
    const title = first === index
      ? `Token ${index + 1} · ID ${id}`
      : `Tokens ${first + 1}–${index + 1} · IDs ${tokens.slice(first, index + 1).map(t => t.id).join(", ")}`;
    pieces.push(
      <span key={index}>
        <span className={`an-token an-token--${TOKEN_SHADES[pieces.length % TOKEN_SHADES.length]}`} title={title}>
          {text.trim() ? text : visible(text) || "·"}
        </span>
        {!text.trim() && "\n".repeat(text.split("\n").length - 1)}
      </span>
    );
    first = index + 1;
  }
  return <div className="an-token-map" aria-label="Tokenized prompt">{pieces}</div>;
}

function LintPanel({ lint, error }) {
  return (
    <section className="panel an-panel an-lint" aria-labelledby="lint-heading">
      <div className="an-panel-heading">
        <div>
          <h2 id="lint-heading">Prompt lint</h2>
          <p>Filler, repetition, and other patterns that can increase token counts.</p>
        </div>
        {lint && <span className="an-count-chip">{countLabel(lint.flag_count, "finding")}</span>}
      </div>
      {error && <p className="an-lint-notice">The lint check could not be loaded. Token counts are available above.</p>}
      {lint?.flag_count === 0 && <p className="an-lint-notice">No lint findings for this prompt.</p>}
      {lint?.flag_count > 0 && (
        <>
          {lint.tokens_wasted_estimate > 0 && (
            <p className="an-lint-notice">
              About <strong>{countLabel(lint.tokens_wasted_estimate, "token")}</strong> could be avoided.
            </p>
          )}
          <ul className="an-findings">
            {lint.flags.map((flag) => (
              <li key={`${flag.start}-${flag.end}-${flag.kind}`}>
                <div className="an-finding-title">
                  <span>{LINT_LABELS[flag.kind] || flag.kind}</span>
                  <code>{visible(flag.text)}</code>
                </div>
                <p>{flag.message}</p>
                <small>
                  {countLabel(flag.tokens, "token")}
                  {flag.wasted > 0 && ` · ${formatter.format(flag.wasted)} avoidable`}
                </small>
              </li>
            ))}
          </ul>
          {lint.truncated && <p className="an-lint-notice">Showing the first {lint.flags.length} findings.</p>}
          <p className="an-lint-note">Lint estimates use the OpenAI o200k_base tokenizer.</p>
        </>
      )}
    </section>
  );
}

async function post(path, data, signal) {
  const response = await fetch(`${API_URL}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
    signal,
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const failure = new Error(
      typeof body.detail === "string" ? body.detail : `Request failed (${response.status}).`,
    );
    failure.status = response.status;
    throw failure;
  }
  return response.json();
}

export default function Analyze({ text, setText, tokenizerLabels }) {
  const [selected, setSelected] = useState(DEFAULT_TOKENIZERS);
  const [analysis, setAnalysis] = useState(null);
  const [activeTokenizer, setActiveTokenizer] = useState("");
  // Static HTML arrives before React can track edits. Only unlock the
  // prompt after the first render so an early paste cannot be overwritten.
  const [ready, setReady] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const request = useRef(null);
  const editor = useRef(null);

  useEffect(() => {
    setReady(true);
    return () => request.current?.abort();
  }, []);

  // The prompt is shared with Compress and can be cleared there too.
  useEffect(() => {
    if (!text.trim()) {
      request.current?.abort();
      setLoading(false);
      setAnalysis(null);
      setError("");
    }
  }, [text]);

  const options = Object.entries(tokenizerLabels);
  const selectedOptions = options.filter(([id]) => selected.includes(id)).map(([id]) => id);
  const canAnalyze = ready && Boolean(text.trim() && selectedOptions.length && !loading);
  const characterCount = Array.from(text).length;
  const lineCount = text ? text.split("\n").length : 0;
  const stale = analysis && (
    analysis.source !== text || analysis.tokenizers.join("|") !== selectedOptions.join("|")
  );
  const missingInput = !text.trim() ? "Enter a prompt to start." : !selectedOptions.length ? "Choose at least one tokenizer." : "";

  function toggleTokenizer(id) {
    setSelected((previous) => previous.includes(id)
      ? previous.filter((selectedId) => selectedId !== id)
      : [...previous, id]);
    setError("");
  }

  function updateText(value) {
    setText(value);
    setError("");
  }

  function useSample() {
    updateText(ANALYZE_SAMPLE);
    track("sample_used", { page: "analyze" });
    editor.current?.focus();
  }

  async function analyze(event) {
    event.preventDefault();
    if (!canAnalyze) return;

    const controller = new AbortController();
    request.current = controller;
    const timeout = setTimeout(() => {
      if (controller.signal.aborted) return;
      controller.abort();
      setError("Analysis took longer than a minute. Try fewer tokenizers or a shorter prompt.");
      setLoading(false);
    }, 60_000);
    setError("");
    setLoading(true);
    try {
      const [tokenResponse, lintResponse] = await Promise.allSettled([
        post("/tokenize", { text, tokenizers: selectedOptions }, controller.signal),
        post("/lint", { text }, controller.signal),
      ]);
      if (controller.signal.aborted) return;
      if (tokenResponse.status === "rejected") throw tokenResponse.reason;
      track("analyze", {
        tokenizers: selectedOptions.length >= 4 ? "4+" : String(selectedOptions.length),
        offline_missing: Object.keys(tokenResponse.value.unavailable || {}).length ? "yes" : "no",
      });

      setAnalysis({
        source: text,
        tokenizers: selectedOptions,
        results: tokenResponse.value.results,
        unavailable: Object.keys(tokenResponse.value.unavailable || {}),
        lint: lintResponse.status === "fulfilled" ? lintResponse.value : null,
        lintError: lintResponse.status === "rejected",
      });
      const counted = Object.keys(tokenResponse.value.results);
      setActiveTokenizer((previous) => (
        counted.includes(previous) ? previous : counted[0]
      ));
    } catch (issue) {
      if (!controller.signal.aborted) {
        setError(friendlyError(issue, issue?.status));
      }
    } finally {
      clearTimeout(timeout);
      if (request.current === controller) request.current = null;
      if (!controller.signal.aborted) setLoading(false);
    }
  }

  useEffect(() => {
    if (!analysis || editor.current?.closest("[hidden]")) return;
    if (document.activeElement?.closest(".an-workbench") || document.activeElement === document.body) {
      const heading = document.getElementById("an-result-title");
      heading?.focus({ preventScroll: true });
      heading?.scrollIntoView({ block: "start" });
    }
  }, [analysis]);

  const activeResult = analysis?.results[activeTokenizer];
  const [activeName, activeEncoding] = tokenizerName(tokenizerLabels[activeTokenizer] || activeTokenizer);

  return (
    <div className="analyze-page">
      <ToolIntro title="Token counter"
        description="Count the tokens in your text with several tokenizers, and find wording you could cut."
        link="How tokenization works" href="#analyze-guide" />

      <FirstRunTip page="analyze" />
      <form className="panel an-workbench" onSubmit={analyze}>
        <section className="an-panel an-editor" aria-labelledby="an-prompt-heading">
          <div className="an-panel-heading">
            <div>
              <h2 id="an-prompt-heading"><label htmlFor="an-prompt">Prompt</label></h2>
            </div>
            <button className="button button-secondary an-sample" type="button" disabled={loading} onClick={useSample}>
              Use sample
            </button>
          </div>
          <div className="an-editor-field">
            <textarea
              id="an-prompt"
              ref={editor}
              value={text}
              readOnly={!ready || loading}
              onChange={(event) => updateText(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) {
                  analyze(event);
                }
              }}
              placeholder="Paste a prompt or passage here…"
              rows={8}
              spellCheck={false}
              aria-describedby="an-editor-meta"
            />
            <div className="an-editor-meta" id="an-editor-meta">
              <span>{countLabel(characterCount, "character")} · {countLabel(lineCount, "line")}</span>
              <button className="an-clear" type="button" disabled={!text || loading} onClick={() => {
                updateText("");
                editor.current?.focus();
              }}>
                Clear
              </button>
            </div>
          </div>
        </section>

        <section className="an-panel an-settings" aria-labelledby="an-tokenizers-heading">
          <div className="an-panel-heading">
            <div>
              <h2 id="an-tokenizers-heading">Tokenizers</h2>
            </div>
            <span className="an-count-chip">{selectedOptions.length} selected</span>
          </div>
          <div className="an-options" role="group" aria-labelledby="an-tokenizers-heading">
            {options.map(([id, label]) => {
              const [name, detail] = tokenizerName(label);
              return (
                <label className="an-option" key={id}>
                  <input type="checkbox" checked={selected.includes(id)} disabled={loading} onChange={() => toggleTokenizer(id)} />
                  <span>
                    <strong>{name}</strong>
                    {detail && <small>{detail}</small>}
                  </span>
                </label>
              );
            })}
          </div>
          <p className="an-settings-note">Counts cover raw prompt text. Chat templates can add tokens.</p>
        </section>

        <div className="an-submit-bar">
          <div className="an-submit-status" id="an-submit-status" role="status">
            {loading && <span>Counting tokens and checking the prompt…</span>}
            {!loading && missingInput && <span>{missingInput}</span>}
            {!loading && !missingInput && !error && !stale && analysis && (
              <a href="#an-result-title">View analysis results</a>
            )}
            {!loading && !missingInput && !error && stale && <span>Run again to update your results.</span>}
          </div>
          <div className="an-editor-actions">
            <span className="an-keyboard-hint" aria-hidden="true"><kbd>⌘ / Ctrl</kbd><kbd>Enter</kbd></span>
            <button className="button button-primary" type="submit" disabled={!canAnalyze}
              aria-keyshortcuts="Control+Enter Meta+Enter" aria-describedby="an-submit-status">
              {loading ? "Analyzing…" : "Analyze prompt"}
            </button>
          </div>
        </div>
        {error && <p className="an-error" role="alert">{error}</p>}
      </form>

      {analysis && activeResult && (
        <div className="an-results">
          <section className="panel an-panel" aria-labelledby="an-result-title" aria-busy={loading}>
            <div className="an-panel-heading">
              <div>
                <h2 id="an-result-title" tabIndex={-1}>Analysis results</h2>
                <p>Compare token counts, then choose a tokenizer to see how it split your text.</p>
              </div>
              {stale && <span className="an-count-chip an-count-chip--stale">Previous analysis</span>}
              {!stale && (
                <SaveRunButton
                  kind="analysis"
                  originalText={analysis.source}
                  result={{ results: analysis.results, lint: analysis.lint }}
                  title={`Analysis · ${analysis.tokenizers.length} tokenizer${analysis.tokenizers.length === 1 ? "" : "s"}`}
                />
              )}
            </div>
            {analysis.unavailable?.length > 0 && (
              <p className="an-offline-note" role="note">
                {analysis.unavailable.map((id) => tokenizerName(tokenizerLabels[id] || id)[0]).join(", ")}
                {analysis.unavailable.length === 1 ? " isn't" : " aren't"} shown: {analysis.unavailable.length === 1 ? "its" : "their"} word
                list isn't on this computer and couldn't be downloaded. Connect to the internet once to add {analysis.unavailable.length === 1 ? "it" : "them"}.
              </p>
            )}
            <div className="an-breakdown">
              <div className="an-comparisons" role="group" aria-label="Token counts by tokenizer">
                {analysis.tokenizers.filter((id) => analysis.results[id]).map((id) => (
                  <button
                    className="an-comparison"
                    type="button"
                    key={id}
                    aria-pressed={id === activeTokenizer}
                    aria-controls="an-viewer"
                    onClick={() => setActiveTokenizer(id)}
                  >
                    <span>{tokenizerName(tokenizerLabels[id] || id)[0]}</span>
                    <strong>{countLabel(analysis.results[id].count, "token")}</strong>
                  </button>
                ))}
              </div>
              <div className="an-viewer" id="an-viewer" aria-labelledby="an-viewer-label">
                <div className="an-viewer-header">
                  <h3 id="an-viewer-label">{activeName}</h3>
                  {activeEncoding && <code>{activeEncoding}</code>}
                </div>
                <TokenMap tokens={activeResult.tokens} />
                {activeResult.count > 0 && (
                  <p className="an-lint-note">Hover over a piece to see its token ID. One character can span several tokens.</p>
                )}
              </div>
            </div>
          </section>
          <LintPanel lint={analysis.lint} error={analysis.lintError} />
        </div>
      )}

      <section className="an-notes" aria-labelledby="an-notes-heading">
        <h2 id="an-notes-heading">Which count applies to your model?</h2>
        <dl>
          <div>
            <dt>GPT-5 and GPT-4o</dt>
            <dd>Use o200k_base, the default here. GPT-4 and GPT-3.5 use cl100k_base.</dd>
          </div>
          <div>
            <dt>Claude</dt>
            <dd>No tokenizer here matches Claude. Anthropic’s <a href="https://platform.claude.com/docs/en/build-with-claude/token-counting">token counting API</a> is free and gives a close estimate for the model you name. Models from Claude 4.7 on count about 30% more tokens for the same text than earlier ones.</dd>
          </div>
          <div>
            <dt>Qwen, Mistral and Llama</dt>
            <dd>Qwen 3 and Mistral v3 have their own counters. The Llama one uses TinyLlama 1.1B, so treat it as a comparison for newer Llama models.</dd>
          </div>
        </dl>
        <p>The count covers your text only. A chat app adds its own instructions and the earlier conversation. If your text does not fit, see <a href="/prompt-is-too-long">how to fix “Prompt is too long”</a>.</p>
      </section>
    </div>
  );
}
