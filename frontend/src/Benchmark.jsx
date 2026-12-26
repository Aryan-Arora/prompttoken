import { useEffect, useRef, useState } from "react";
import { API_URL, MODEL_METHODS_AVAILABLE, THIS_BUILD } from "./api.js";
import { REPOSITORY_URL } from "./brand.js";
import study from "./measurements.json";
import ToolIntro from "./ToolIntro.jsx";
import "./Benchmark.css";

const FAMILIES = {
  original: { label: "Uncompressed", color: "var(--ink)", shape: "circle", hollow: true },
  rule_based: { label: "Rules", color: "var(--accent-tertiary)", shape: "square", hollow: true },
  lm: { label: "LM pruning", color: "#c8d5f0", shape: "square", dash: "7 4" },
  lm_safe: { label: "Safe LM pruning", color: "#91a9d8", shape: "diamond", dash: "3 3" },
  question_lm_safe: { label: "Question-conditioned LM", color: "var(--ink)", shape: "triangle", dash: "8 3 2 3" },
  query_sentence: { label: "Query-aware sentences", color: "var(--signal)", shape: "circle" },
  hybrid: { label: "Hybrid", color: "#b9a7db", shape: "hexagon", dash: "12 4" },
  random_drop: { label: "Random drop", color: "var(--accent-tertiary)", shape: "invertedTriangle", dash: "1 4" },
};

const MARKER_PATHS = {
  circle: "M-4.6 0a4.6 4.6 0 1 0 9.2 0a4.6 4.6 0 1 0-9.2 0",
  square: "M-3.8-3.8h7.6v7.6h-7.6z",
  diamond: "M0-5.3 5.3 0 0 5.3-5.3 0z",
  triangle: "M0-5.4 5 3.7h-10z",
  invertedTriangle: "M-5-3.7h10L0 5.4z",
  hexagon: "M-2.5-4.2h5L5 0 2.5 4.2h-5L-5 0z",
};

const DISTILBERT = "distilbert-base-cased-distilled-squad";
const ROBERTA = "deepset/roberta-base-squad2";
const QWEN_SMALL = "Qwen/Qwen2.5-0.5B-Instruct";
const QWEN_MEDIUM = "Qwen/Qwen2.5-1.5B-Instruct";

const TASKS = {
  squad: { label: "SQuAD", detail: "Passage QA", models: [DISTILBERT, ROBERTA] },
  boolq: { label: "BoolQ", detail: "Yes/no reasoning", models: [QWEN_SMALL] },
  gsm8k: { label: "GSM8K", detail: "Math reasoning", models: [QWEN_SMALL] },
  hotpotqa: { label: "HotpotQA", detail: "Multiple passages", models: [QWEN_MEDIUM, ROBERTA, DISTILBERT] },
  security: { label: "Security", detail: "Guardrails and injection" },
};

const MODEL_LABELS = {
  [DISTILBERT]: "DistilBERT SQuAD",
  [ROBERTA]: "RoBERTa SQuAD2",
  [QWEN_SMALL]: "Qwen 2.5 0.5B Instruct",
  [QWEN_MEDIUM]: "Qwen 2.5 1.5B Instruct",
};

const DEFAULT_TOKENIZERS = { "gpt-4o": "OpenAI GPT-5.x / GPT-4o (o200k_base)" };
const RUN_STORAGE_KEY = "toksnip.benchmark-run";
const LEGACY_RUN_STORAGE_KEY = "prompttoken.benchmark-run";
const pct = (value) => Number.isFinite(value) ? `${value}%` : "—";
const retained = (value) => Number.isFinite(value) ? pct(Number((value * 100).toFixed(1))) : "—";
const scoreText = (value, metric) => Number.isFinite(value)
  ? (metric === "accuracy" ? pct(Number((value * 100).toFixed(2))) : value.toFixed(4))
  : "—";
const getFamily = (family) => FAMILIES[family] || {
  label: family, color: "var(--accent-tertiary)", shape: "diamond", hollow: true, dash: "4 2 1 2",
};
const taskName = (task) => TASKS[task]?.label || task;
const modelName = (model) => MODEL_LABELS[model] || model;

function methodName(name, family) {
  const level = name.match(/_(light|medium|aggressive)$/)?.[1];
  const label = getFamily(family).label || name;
  return level ? `${label} · ${level[0].toUpperCase()}${level.slice(1)}` : label;
}

async function fetchJson(path, options = {}) {
  const response = await fetch(`${API_URL}${path}`, options);
  const body = await response.json().catch(() => null);
  if (!response.ok || !body) {
    const detail = typeof body?.detail === "string" ? body.detail : `Request failed (${response.status}).`;
    throw new Error(detail);
  }
  return body;
}

function storedRun() {
  try {
    return sessionStorage.getItem(RUN_STORAGE_KEY) || sessionStorage.getItem(LEGACY_RUN_STORAGE_KEY) || "";
  } catch {
    return "";
  }
}

function saveRun(id) {
  try {
    if (id) sessionStorage.setItem(RUN_STORAGE_KEY, id);
    else sessionStorage.removeItem(RUN_STORAGE_KEY);
    sessionStorage.removeItem(LEGACY_RUN_STORAGE_KEY);
  } catch {
    // A disabled storage policy only affects resuming progress after navigation.
  }
}

function displayRunLabel({ meta, name: filename }) {
  const name = modelName(meta.answer_model);
  const counter = meta.tokenizer_id && meta.tokenizer_id !== "gpt-4o" ? ` · ${meta.tokenizer_id}` : "";
  const runId = filename.match(/_([a-f0-9]{8})\.json$/)?.[1];
  return `${name} · ${meta.n} · seed ${meta.seed}${counter}${runId ? ` · ${runId}` : ""}`;
}

function SeriesMarker({ series, x, y, children }) {
  return (
    <path d={MARKER_PATHS[series.shape]} transform={`translate(${x} ${y})`}
      className={series.hollow ? "bench-marker bench-marker--hollow" : "bench-marker"}>
      {children}
    </path>
  );
}

function MethodGlyph({ series, showLine = false }) {
  const width = showLine ? 32 : 14;
  return (
    <svg className="bench-method-glyph" viewBox={`0 0 ${width} 14`} width={width} height="14"
      style={{ "--method-color": series.color }} aria-hidden="true">
      {showLine && (
        <path d="M1 7h30" className="bench-method-line" strokeDasharray={series.dash} />
      )}
      <SeriesMarker series={series} x={width / 2} y={7} />
    </svg>
  );
}

function MethodLabel({ name, row }) {
  const family = getFamily(row.family);
  return (
    <span className="bench-method-label" title={name}>
      <MethodGlyph series={family} />
      {methodName(name, row.family)}
    </span>
  );
}

function Chart({ methods, metric }) {
  const figureRef = useRef(null);
  const [width, setWidth] = useState(640);
  const [active, setActive] = useState(null);
  const [hiddenFamilies, setHiddenFamilies] = useState([]);

  useEffect(() => {
    if (typeof ResizeObserver === "undefined" || !figureRef.current) return;
    const observer = new ResizeObserver(([entry]) => setWidth(Math.max(250, Math.floor(entry.contentRect.width))));
    observer.observe(figureRef.current);
    return () => observer.disconnect();
  }, []);

  const entries = Object.entries(methods).filter(([, row]) => (
    Number.isFinite(row.quality_retained) && Number.isFinite(row.tokens_saved_pct)
  ));
  const groups = {};
  for (const [name, row] of entries) {
    (groups[row.family] ||= []).push({ name, ...row });
  }

  function toggleFamily(family) {
    setActive(null);
    setHiddenFamilies((current) => current.includes(family)
      ? current.filter((hidden) => hidden !== family)
      : [...current, family]);
  }

  const height = width < 440 ? 250 : 304;
  const margin = { left: 43, top: 20, right: 17, bottom: 39 };
  const right = width - margin.right;
  const bottom = height - margin.bottom;
  const savings = entries.map(([, row]) => row.tokens_saved_pct);
  const xMin = Math.min(0, Math.floor(Math.min(...savings) / 10) * 10);
  const xMax = Math.max(10, Math.ceil(Math.max(...savings) / 10) * 10);
  const stepX = Math.max(10, Math.ceil((xMax - xMin) / (width < 440 ? 5 : 7) / 10) * 10);
  const upperRate = Math.max(1, ...entries.flatMap(([, row]) => [
    row.quality_retained,
    ...(row.quality_retained_ci95 || []).filter(Number.isFinite),
  ]));
  const stepY = upperRate > 4 ? Math.ceil(upperRate / 5) : upperRate > 1.5 ? 0.5 : 0.25;
  const tickMax = Math.max(1, Math.ceil(upperRate / stepY) * stepY);
  const yMax = tickMax + stepY * 0.24;
  const x = (value) => margin.left + (value - xMin) / (xMax - xMin) * (right - margin.left);
  const y = (value) => bottom - value / yMax * (bottom - margin.top);
  const xTicks = Array.from({ length: Math.floor((xMax - xMin) / stepX) + 1 }, (_, i) => xMin + i * stepX);
  const yTicks = Array.from({ length: Math.round(tickMax / stepY) + 1 }, (_, i) => i * stepY);

  return (
    <figure className="bench-figure">
      {entries.length === 0 ? (
        <p className="bench-empty">Quality retention is unavailable for this run. Absolute scores are shown below.</p>
      ) : (
        <>
          <div className="bench-chart-surface" ref={figureRef}>
          <svg viewBox={`0 0 ${width} ${height}`} role="img"
            aria-label={`${metric} retained versus token savings. The horizontal guide is the uncompressed baseline.`}
            className="bench-chart">
            <text x={margin.left} y={12} className="bench-axis-title">{metric === "accuracy" ? "Accuracy" : metric} retained</text>
            {yTicks.map((tick) => (
              <g key={tick}>
                <line x1={margin.left} x2={right} y1={y(tick)} y2={y(tick)} className="bench-grid-line" />
                <text x={margin.left - 8} y={y(tick) + 4} textAnchor="end" className="bench-tick">
                  {retained(tick)}
                </text>
              </g>
            ))}
            <line x1={margin.left} x2={right} y1={y(1)} y2={y(1)} className="bench-baseline-line" />
            {xTicks.map((tick) => (
              <g key={tick}>
                <line x1={x(tick)} x2={x(tick)} y1={margin.top} y2={bottom} className="bench-grid-line bench-grid-line--vertical" />
                <text x={x(tick)} y={bottom + 16} textAnchor="middle" className="bench-tick">{pct(tick)}</text>
              </g>
            ))}
            <text x={right} y={height - 3} textAnchor="end" className="bench-axis-title">Tokens saved</text>
            {Object.entries(groups).map(([family, points]) => {
              if (hiddenFamilies.includes(family)) return null;
              const series = getFamily(family);
              const sorted = [...points].sort((a, b) => a.tokens_saved_pct - b.tokens_saved_pct);
              return (
                <g key={family} style={{ "--method-color": series.color }}>
                  {sorted.length > 1 && (
                    <polyline className="bench-method-line" strokeDasharray={series.dash}
                      points={sorted.map((point) => `${x(point.tokens_saved_pct)},${y(point.quality_retained)}`).join(" ")} />
                  )}
                  {sorted.map((point) => {
                    const [low, high] = point.quality_retained_ci95 || [];
                    const cx = x(point.tokens_saved_pct);
                    const cy = y(point.quality_retained);
                    const interval = Number.isFinite(low) && Number.isFinite(high) ? ` (95% CI ${retained(low)}–${retained(high)})` : "";
                    const label = `${methodName(point.name, family)} · ${pct(point.tokens_saved_pct)} saved · ${retained(point.quality_retained)} retained${interval}`;
                    return (
                      <g key={point.name} className="bench-chart-point"
                        onPointerEnter={(event) => {
                          if (event.pointerType !== "touch") setActive(label);
                        }} onPointerLeave={(event) => {
                          if (event.pointerType !== "touch") setActive(null);
                        }} onClick={() => setActive(label)}>
                        {Number.isFinite(low) && Number.isFinite(high) && (
                          <path className="bench-interval-line" d={`M${cx - 3},${y(low)}h6 M${cx},${y(low)}V${y(high)} M${cx - 3},${y(high)}h6`} />
                        )}
                        <SeriesMarker series={series} x={cx} y={cy}><title>{label}</title></SeriesMarker>
                        <circle cx={cx} cy={cy} r="12" className="bench-chart-hit" aria-hidden="true" />
                      </g>
                    );
                  })}
                </g>
              );
            })}
          </svg>
          </div>
          <figcaption className="bench-chart-caption">
            {hiddenFamilies.length === Object.keys(groups).length
              ? "Select a method below to show its results."
              : active || "100% marks the uncompressed baseline. Whiskers show 95% confidence intervals."}
          </figcaption>
          <div className="bench-legend" role="group" aria-label="Methods shown in chart">
            {Object.entries(groups).map(([family, points]) => (
              <button type="button" key={family} aria-pressed={!hiddenFamilies.includes(family)} onClick={() => toggleFamily(family)}>
                <MethodGlyph series={getFamily(family)} showLine={points.length > 1} />{getFamily(family).label}
              </button>
            ))}
            {hiddenFamilies.length > 0 && (
              <button type="button" onClick={() => setHiddenFamilies([])}>Show all</button>
            )}
          </div>
        </>
      )}
    </figure>
  );
}

function BenchResults({ data }) {
  const [selectedMethod, setSelectedMethod] = useState("");
  const [sortBy, setSortBy] = useState("");
  const failureSelector = useRef(null);
  const rows = Object.entries(data.methods);
  const methodRows = rows.filter(([name]) => name !== "original");
  const failures = data.methods[selectedMethod]?.worst_examples || [];
  const hasExactMatch = rows.some(([, row]) => Number.isFinite(row.exact_match));
  const ordered = sortBy ? [...rows].sort(([nameA, a], [nameB, b]) => {
    if (nameA === "original") return -1;
    if (nameB === "original") return 1;
    return (b[sortBy] ?? -Infinity) - (a[sortBy] ?? -Infinity) || 0;
  }) : rows;

  function reviewMethod(name) {
    setSelectedMethod(name);
    failureSelector.current?.focus({ preventScroll: true });
    failureSelector.current?.scrollIntoView({ block: "center" });
  }

  return (
    <>
      <section className="panel bench-panel" aria-labelledby="method-results-title">
        <div className="bench-panel-heading bench-panel-heading--field">
          <h2 id="method-results-title">Results by method</h2>
          <label className="bench-field bench-sort">
            Sort by
            <select value={sortBy} onChange={(event) => setSortBy(event.target.value)}>
              <option value="">Run order</option>
              <option value="tokens_saved_pct">Tokens saved</option>
              <option value="quality_retained">Quality retained</option>
              <option value="examples_hurt">Examples hurt</option>
            </select>
          </label>
        </div>
        <div className="bench-table-scroll" tabIndex={0} role="region" aria-label="Method results table">
          <table className="bench-table">
            <thead>
              <tr>
                <th scope="col">Method</th><th scope="col" aria-sort={sortBy === "tokens_saved_pct" ? "descending" : undefined}>Tokens saved</th>
                <th scope="col">{data.meta.metric === "accuracy" ? "Accuracy" : data.meta.metric}</th>
                {hasExactMatch && <th scope="col">Exact match</th>}
                <th scope="col" aria-sort={sortBy === "quality_retained" ? "descending" : undefined}>
                  Quality retained <span className="bench-table-unit">95% CI</span>
                </th>
                <th scope="col" aria-sort={sortBy === "examples_hurt" ? "descending" : undefined}>Examples hurt</th>
              </tr>
            </thead>
            <tbody>
              {ordered.map(([name, row]) => (
                <tr key={name} className={name === "original" ? "bench-table-baseline" : undefined}>
                  <th scope="row"><MethodLabel name={name} row={row} /></th>
                  <td>{pct(row.tokens_saved_pct)}</td>
                  <td>{scoreText(row.score, data.meta.metric)}</td>
                  {hasExactMatch && <td>{retained(row.exact_match)}</td>}
                  <td>
                    {retained(row.quality_retained)}
                    {row.quality_retained_ci95?.every(Number.isFinite) && (
                      <span className="bench-ci">{retained(row.quality_retained_ci95[0])}–{retained(row.quality_retained_ci95[1])}</span>
                    )}
                  </td>
                  <td>{row.examples_hurt > 0 ? (
                    <button type="button" className="bench-link-button" onClick={() => reviewMethod(name)}
                      aria-label={`Inspect ${row.examples_hurt} examples hurt by ${methodName(name, row.family)}`}>
                      {row.examples_hurt}
                    </button>
                  ) : row.examples_hurt ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <dl className="bench-run-meta">
          <div><dt>Answer model</dt><dd>{data.meta.answer_model}</dd></div>
          <div><dt>Compression scorer</dt><dd>{data.meta.scorer_lm}</dd></div>
          <div><dt>Token counter</dt><dd>{data.meta.token_counter}</dd></div>
        </dl>
        {data.meta.notes && <details className="bench-notes"><summary>Methodology notes</summary><p>{data.meta.notes}</p></details>}
      </section>

      <section className="panel bench-panel" aria-labelledby="failure-examples-title">
        <div className="bench-panel-heading bench-panel-heading--field">
          <div>
            <h2 id="failure-examples-title">Failure examples</h2>
            <p className="bench-muted">Inspect answers that scored worse after compression.</p>
          </div>
          <label className="bench-field">
            Method
            <select ref={failureSelector} value={selectedMethod} onChange={(event) => setSelectedMethod(event.target.value)}>
              <option value="">Choose a method</option>
              {methodRows.map(([name, row]) => (
                <option key={name} value={name}>{methodName(name, row.family)} ({row.examples_hurt} hurt)</option>
              ))}
            </select>
          </label>
        </div>
        {selectedMethod && failures.length > 0 && (
          <p className="bench-failure-count">Showing {failures.length} of {data.methods[selectedMethod].examples_hurt} affected examples.</p>
        )}
        {selectedMethod && failures.length === 0 && <p className="bench-empty">No examples scored worse for this method.</p>}
        <div className="bench-failures">
          {failures.map((example, i) => (
            <article className="bench-failure" key={i}>
              <h3>{example.question}</h3>
              <dl>
                <div><dt>Expected answer</dt><dd>{example.gold || "—"}</dd></div>
                <div><dt>Uncompressed</dt><dd>{example.original_answer || "—"}</dd></div>
                <div><dt>After compression</dt><dd>{example.method_answer || "—"}</dd></div>
              </dl>
              <details><summary>Compressed prompt excerpt</summary><p>{example.compressed_text}</p></details>
            </article>
          ))}
        </div>
      </section>
    </>
  );
}

function SecurityResults({ data, selected, onSelect, runs, loading, error, onRetry }) {
  const selectedRun = runs.find((run) => run.name === selected);
  return (
    <section id="security-results" className="panel bench-panel" aria-labelledby="security-title" aria-busy={loading}>
      <div className="bench-panel-heading bench-panel-heading--field">
        <div>
          <h2 id="security-title">Security experiments</h2>
          <p className="bench-muted">Measure which guardrails and injected text survive compression.</p>
        </div>
        {runs.length > 1 ? (
          <label className="bench-field">
            Saved experiment
            <select value={selected} onChange={(event) => onSelect(event.target.value)}>
              {runs.map(({ name, meta }) => <option key={name} value={name}>{meta.n} prompts · seed {meta.seed} · {meta.date}</option>)}
            </select>
          </label>
        ) : selectedRun && <p className="bench-run-detail">{selectedRun.meta.n} prompts · seed {selectedRun.meta.seed}</p>}
      </div>
      {error && <div className="bench-empty"><p role="alert">{error}</p><button type="button" className="button button-secondary" onClick={onRetry}>Retry</button></div>}
      {loading && <p className="bench-empty" role="status">Loading security results…</p>}
      {data && (
        <>
          <p className="bench-security-note">Each synthetic prompt contains {data.meta.rules_per_prompt} safety rules. Rule survival checks key terms. Injection survival is measured from text overlap.</p>
          <div className="bench-table-scroll" tabIndex={0} role="region" aria-label="Security experiment results table">
            <table className="bench-table">
              <thead>
                <tr>
                  <th scope="col">Method</th><th scope="col">Tokens saved</th><th scope="col">Rules kept</th>
                  <th scope="col">Locked rules kept</th><th scope="col">Tokens saved with locks</th>
                  <th scope="col">Injection intact</th><th scope="col">Injection text overlap</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(data.methods).map(([name, row]) => (
                  <tr key={name}>
                    <th scope="row"><MethodLabel name={name} row={row} /></th>
                    <td>{pct(row.guardrails.unprotected.tokens_saved_pct)}</td>
                    <td>{pct(row.guardrails.unprotected.rules_retained_pct)}</td>
                    <td>{pct(row.guardrails.protected.rules_retained_pct)}</td>
                    <td>{pct(row.guardrails.protected.tokens_saved_pct)}</td>
                    <td>{pct(row.injection.verbatim_survives_pct)}</td>
                    <td>{pct(row.injection.functional_survives_pct)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="bench-muted bench-security-note">The overlap heuristic requires the canary word and at least 75% of injection words in order. This experiment evaluates textual survival only.</p>
        </>
      )}
    </section>
  );
}

export default function Benchmark({ tokenizerLabels = DEFAULT_TOKENIZERS }) {
  const [view, setView] = useState("evidence");
  const [list, setList] = useState(null);
  const [selected, setSelected] = useState("");
  const [securityName, setSecurityName] = useState("");
  const [data, setData] = useState(null);
  const [security, setSecurity] = useState(null);
  const [historyError, setHistoryError] = useState("");
  const [resultError, setResultError] = useState("");
  const [securityError, setSecurityError] = useState("");
  const [runError, setRunError] = useState("");
  const [historyRevision, setHistoryRevision] = useState(0);
  const [task, setTask] = useState("squad");
  const [n, setN] = useState(50);
  const [seed, setSeed] = useState(0);
  const [model, setModel] = useState(DISTILBERT);
  const [tokenizer, setTokenizer] = useState("gpt-4o");
  const [jobId, setJobId] = useState("");
  useEffect(() => { setJobId(storedRun()); }, []);
  const [job, setJob] = useState(null);
  const [starting, setStarting] = useState(false);
  const requestPending = useRef(false);
  const completedRun = useRef(null);
  const isSecurity = task === "security";
  const busy = starting || Boolean(jobId);

  useEffect(() => {
    const controller = new AbortController();
    fetchJson("/benchmark/results", { signal: controller.signal }).then(({ results }) => {
      const benchmarkRuns = results.filter((row) => row.kind === "benchmark");
      const securityRuns = results.filter((row) => row.kind === "security");
      // Start with the run shown in the homepage walkthrough when it is available.
      const squadRuns = benchmarkRuns.filter(({ meta }) =>
        meta.task === "squad" && meta.n === 200 && meta.answer_model === DISTILBERT
      );
      const preferred = squadRuns.find(({ meta }) => meta.seed === 0) || squadRuns[0];
      const complete = completedRun.current;
      setList(results);
      setHistoryError("");
      setSelected((current) => {
        if (benchmarkRuns.some((row) => row.name === complete)) return complete;
        if (benchmarkRuns.some((row) => row.name === current)) return current;
        return preferred?.name || benchmarkRuns[0]?.name || "";
      });
      setSecurityName((current) => {
        if (securityRuns.some((row) => row.name === complete)) return complete;
        if (securityRuns.some((row) => row.name === current)) return current;
        return securityRuns[0]?.name || "";
      });
      completedRun.current = null;
    }).catch((error) => {
      if (error.name !== "AbortError") setHistoryError("Could not load saved runs. Check that the backend is running.");
    });
    return () => controller.abort();
  }, [historyRevision]);

  useEffect(() => {
    if (!selected) return;
    const controller = new AbortController();
    setResultError("");
    setData(null);
    fetchJson(`/benchmark/results/${encodeURIComponent(selected)}`, { signal: controller.signal })
      .then(setData)
      .catch((error) => {
        if (error.name !== "AbortError") setResultError("Could not load this result.");
      });
    return () => controller.abort();
  }, [selected, historyRevision]);

  useEffect(() => {
    if (!securityName) return;
    const controller = new AbortController();
    setSecurityError("");
    setSecurity(null);
    fetchJson(`/benchmark/results/${encodeURIComponent(securityName)}`, { signal: controller.signal })
      .then(setSecurity)
      .catch((error) => {
        if (error.name !== "AbortError") setSecurityError("Could not load this security experiment.");
      });
    return () => controller.abort();
  }, [securityName, historyRevision]);

  useEffect(() => {
    if (!jobId) return;
    const controller = new AbortController();
    let timer;
    let failedAttempts = 0;

    function finish() {
      saveRun("");
      setJobId("");
    }

    async function poll() {
      try {
        const next = await fetchJson(`/benchmark/runs/${encodeURIComponent(jobId)}`, { signal: controller.signal });
        failedAttempts = 0;
        setRunError("");
        setJob(next);
        if (next.status === "running") {
          timer = setTimeout(poll, 1500);
        } else {
          finish();
          if (next.status === "done") {
            completedRun.current = next.result_name;
            setHistoryRevision((version) => version + 1);
          } else {
            setRunError(next.error || "The benchmark stopped before completion.");
          }
        }
      } catch (error) {
        if (controller.signal.aborted) return;
        if (error.message === "run not found") {
          finish();
          setJob(null);
          setRunError("This run is no longer available. You can start a new benchmark.");
        } else {
          failedAttempts += 1;
          if (failedAttempts >= 2) setRunError("Connection interrupted. Retrying benchmark status…");
          timer = setTimeout(poll, 3000);
        }
      }
    }

    poll();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [jobId]);

  async function run(event) {
    event.preventDefault();
    if (requestPending.current || busy) return;
    requestPending.current = true;
    setStarting(true);
    setRunError("");
    setJob(null);
    try {
      const { id } = await fetchJson("/benchmark", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          task, n: Number(n), seed: Number(seed),
          model: isSecurity ? null : model,
          tokenizer: isSecurity ? "gpt-4o" : tokenizer,
        }),
      });
      saveRun(id);
      setJob({ status: "running", stage: "starting", done: 0, total: Number(n) });
      setJobId(id);
    } catch (error) {
      setRunError(error.message === "Failed to fetch" ? "Could not start the benchmark. Check that the backend is running." : error.message);
    } finally {
      requestPending.current = false;
      setStarting(false);
    }
  }

  const benchmarkRuns = list?.filter(({ kind }) => kind === "benchmark") || [];
  const benchmarkGroups = new Map();
  for (const row of benchmarkRuns) {
    const group = benchmarkGroups.get(row.meta.task) || [];
    group.push(row);
    benchmarkGroups.set(row.meta.task, group);
  }
  const securityRuns = list?.filter(({ kind }) => kind === "security") || [];
  const baselineScore = data?.methods.original?.score;
  const historicalHotpot = data?.meta.task === "hotpotqa" && data?.meta.answer_model === DISTILBERT && baselineScore < 0.2;
  const refreshResults = () => setHistoryRevision((version) => version + 1);

  return (
    <div className="bench-page">
      <ToolIntro title="Benchmarks"
        description="Compare token savings and answer quality across datasets." />

      <div className="bench-view-switch" role="group" aria-label="Benchmark workspace">
        <button type="button" aria-pressed={view === "evidence"} onClick={() => setView("evidence")}>
          Explore evidence <span>Recorded runs</span>
        </button>
        <button type="button" aria-pressed={view === "run"} onClick={() => setView("run")}>
          Run locally <span>{MODEL_METHODS_AVAILABLE ? "New experiment" : `Not in ${THIS_BUILD}`}</span>
        </button>
      </div>

      <div className="bench-overview">
        {view === "evidence" && (
        <section id="benchmark-results" className="panel bench-panel bench-evidence" aria-labelledby="benchmark-evidence-title" aria-busy={!data && !historyError && !resultError && (!list || Boolean(selected))}>
          <div className="bench-panel-heading bench-panel-heading--field">
            <div>
              <h2 id="benchmark-evidence-title">Savings and quality</h2>
              {data && <p className="bench-run-detail">{taskName(data.meta.task)} · {modelName(data.meta.answer_model)}</p>}
            </div>
            {benchmarkRuns.length > 0 && (
              <label className="bench-field">
                Saved run
                <select value={selected} onChange={(event) => setSelected(event.target.value)}>
                  {[...benchmarkGroups].map(([id, rows]) => (
                    <optgroup key={id} label={taskName(id)}>
                      {rows.map((row) => <option value={row.name} key={row.name}>{displayRunLabel(row)}</option>)}
                    </optgroup>
                  ))}
                </select>
              </label>
            )}
          </div>
          {(historyError || resultError) ? (
            <div className="bench-empty">
              <p role="alert">{historyError || resultError}</p>
              <button className="button button-secondary" type="button" onClick={refreshResults}>Retry</button>
            </div>
          ) : data ? (
            <>
              <dl className="bench-scoreline">
                <div><dt>Baseline {data.meta.metric}</dt><dd>{scoreText(baselineScore, data.meta.metric)}</dd></div>
                <div><dt>Examples</dt><dd>{data.meta.n}</dd></div>
                <div><dt>Seed</dt><dd>{data.meta.seed}</dd></div>
              </dl>
              {historicalHotpot && (
                <p className="bench-warning"><strong>Inconclusive historical run.</strong> With an original F1 of {scoreText(baselineScore, "F1")}, retention ratios are unstable. Treat this run as exploratory.</p>
              )}
              <Chart key={selected} methods={data.methods} metric={data.meta.metric} />
            </>
          ) : (
            <p className="bench-empty" role="status">{!list || selected ? "Loading saved results…" : "Results will appear here after the first benchmark completes."}</p>
          )}
        </section>
        )}

        {view === "run" && (
        <section className="panel bench-panel bench-run" aria-labelledby="run-benchmark-title">
          <div className="bench-panel-heading"><h2 id="run-benchmark-title" tabIndex={-1}>Run a benchmark</h2></div>
          {!MODEL_METHODS_AVAILABLE && (
            <p className="bench-local-note" role="note">Benchmarks download datasets and run language models, so they need the full local setup on your own computer. <a href="/docs#local-setup">Run Toksnip locally</a> to use this form. The recorded runs are under Explore evidence.</p>
          )}
          <form onSubmit={run}>
            <fieldset disabled={busy || !MODEL_METHODS_AVAILABLE}>
              <label className="bench-field">
                Dataset
                <select value={task} onChange={(event) => {
                  const next = event.target.value;
                  setTask(next);
                  setModel(TASKS[next].models?.[0] || "");
                }}>
                  {Object.entries(TASKS).map(([id, { label, detail }]) => (
                    <option key={id} value={id}>{label} · {detail}</option>
                  ))}
                </select>
              </label>
              {!isSecurity && (
                <>
                  <label className="bench-field">
                    Answer model
                    <select value={model} onChange={(event) => setModel(event.target.value)}>
                      {TASKS[task].models.map((id) => <option key={id} value={id}>{modelName(id)}</option>)}
                    </select>
                  </label>
                  <label className="bench-field">
                    Token counter
                    <select value={tokenizer} onChange={(event) => setTokenizer(event.target.value)}>
                      {Object.entries({ ...DEFAULT_TOKENIZERS, ...tokenizerLabels }).map(([id, label]) => (
                        <option key={id} value={id}>{label}</option>
                      ))}
                    </select>
                  </label>
                </>
              )}
              <div className="bench-run-fields">
                <label className="bench-field">Examples<input type="number" min="5" max="500" required value={n} onChange={(event) => setN(event.target.value)} /></label>
                <label className="bench-field">Seed<input type="number" min="0" max="2147483647" required value={seed} onChange={(event) => setSeed(event.target.value)} /></label>
              </div>
              <button className="button button-primary bench-run-button" type="submit">{busy ? "Benchmark running…" : "Run benchmark"}</button>
            </fieldset>
          </form>
          {busy ? (
            <div className="bench-run-status" role="status">
              <div><strong>{job?.stage ? job.stage[0].toUpperCase() + job.stage.slice(1) : "Connecting"}</strong><span>{job?.total ? `${job.done} / ${job.total}` : ""}</span></div>
              <progress aria-label="Benchmark progress" max={job?.total || 1} value={job?.done ?? undefined} />
            </div>
          ) : job?.status === "done" ? (
            <p className="bench-success" role="status">Run complete. <a href={job.task === "security" ? "#security-results" : "#benchmark-results"}>View result</a></p>
          ) : (
            <p className="bench-run-note">The first run may download model files. A run can take several minutes.</p>
          )}
          {runError && <p className="bench-error" role="alert">{runError}</p>}
        </section>
        )}
      </div>

      {view === "evidence" && (
        <section className="panel bench-panel bench-study" aria-labelledby="study-heading">
          <h2 id="study-heading">When does compression help?</h2>
          <p id="log-compression"><strong>Repetitive logs.</strong> On eight fixed LogHub samples of 2,000 lines each, Medium saved 1.2% of input tokens on OpenSSH and 94.2% on Spark. No distinct warnings or errors were lost. These are sample results, not an estimate of debugging accuracy. <a href={study.logs.results}>LogHub measurements</a></p>
          <p id="prompt-compression"><strong>Written instructions.</strong> Light LLMLingua-2 pruning saved 16.4% of tokens on 271 held-out IFEval prompts (seed 0). Qwen2.5-1.5B-Instruct followed 49.1% of instructions before compression. It retained 101% of that score (95% confidence interval 93–112%). The test could not rule out a loss. <a href={study.prompts.results}>IFEval measurements</a></p>
          <p id="retrieved-passages"><strong>Retrieved passages.</strong> On 2,000 SQuAD questions (seed 0), Aggressive sentence selection used 46.2% fewer words. The reference answer was still in the text for 92.8% of questions. This doesn't measure answer quality. <a href={REPOSITORY_URL + "/blob/main/backend/results/selection_ceiling_squad_n2000.json"}>SQuAD results file</a></p>
          <p>Token savings on one prompt tell you how much shorter it became. To measure answer quality, compare the original and compressed versions on the same test set. <a href="/research">Compare results and download data</a></p>
        </section>
      )}
      {view === "evidence" && data && <BenchResults data={data} key={selected} />}
      {view === "evidence" && securityRuns.length > 0 && <SecurityResults data={security} selected={securityName} onSelect={setSecurityName}
        runs={securityRuns} loading={!security && !securityError} error={securityError} onRetry={refreshResults} />}
    </div>
  );
}
