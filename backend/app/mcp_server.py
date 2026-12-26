"""Local MCP transport for Toksnip's shared prompt services."""

import functools
from typing import Annotated, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

import os
import shlex
import subprocess
import time

from . import file_reader, local_stats, log_sources, logs, services, share, tokenizers
from ._version import engine_version
from .sample_log import SAMPLE_NAME, sample_log


class ProtectedSpan(BaseModel):
    start: Annotated[int, Field(ge=0, description="Inclusive character offset in the prompt")]
    end: Annotated[int, Field(gt=0, description="Exclusive character offset in the prompt")]


class TokenizerCatalogOutput(BaseModel):
    tokenizers: list[str]
    details: dict[str, dict]


class ProcessingState(BaseModel):
    local: bool
    stored: bool
    forwarded: bool


class AnalysisConsent(BaseModel):
    operation: Literal["analysis_only"]
    prompt_changed: bool
    prompt_forwarded: bool


class AnalysisOutput(BaseModel):
    results: dict[str, dict]
    lint: dict
    processing: ProcessingState
    consent: AnalysisConsent


class ApprovalState(BaseModel):
    status: Literal["preview_only"]
    requires_user_approval: bool
    approved_for_use: bool
    inserted_or_forwarded: bool
    instruction: str


class CompressionPreviewOutput(BaseModel):
    compressed: str
    segments: list[dict] | None = None
    removed: list[str] | None = None
    protected: dict[str, int]
    lost: list[dict]
    tokens: dict[str, dict]
    latency_ms: float
    approval: ApprovalState
    auto: dict | None = None
    warnings: list[dict] = []
    cache: dict | None = None
    note: dict | None = None
    sentences_removed: int | None = None
    error_check: dict | None = None
    meaning_changes: list[dict] = []
    unavailable_tokenizers: dict[str, str] | None = None


def _expected_errors(fn):
    """Bad input and missing local files are expected: pass their message to the model instead of
    the SDK's generic "Error executing tool"."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except (services.ServiceInputError, services.ServiceDependencyError) as exc:
            raise ToolError(str(exc)) from exc
    return wrapper


READ_ONLY_LOCAL = ToolAnnotations(
    read_only_hint=True,
    open_world_hint=False,
)

READ_ONLY_PROMPT = ToolAnnotations(
    read_only_hint=True,
    open_world_hint=True,
)

mcp = MCPServer(
    "Toksnip",
    version=engine_version(),
    instructions=(
        "Toksnip analyzes and compresses prompts locally. Analysis and compression "
        "results are previews only. Never replace, paste, forward, submit, or send a "
        "compressed prompt without the user's explicit approval after they see the preview. "
        "Do not describe answer quality as measured for a single prompt. "
        "To save tokens, use read_file_compressed / read_files_compressed instead of reading long "
        "logs, saved command output or documents yourself, and run_command_compressed (when available) "
        "for test, build or log commands with long output: the full text then never enters the "
        "conversation. Read source code normally: it is kept as it is, so nothing is saved. After using "
        "these tools, tell the user the before and after token counts from the first line of the reply. "
        "compress_prompt only helps with text that is not already in the conversation."
    ),
)


@mcp.tool(
    title="List Toksnip tokenizers",
    annotations=READ_ONLY_LOCAL,
)
@_expected_errors
def list_tokenizers() -> TokenizerCatalogOutput:
    """List tokenizer IDs available to local Toksnip analysis."""
    return TokenizerCatalogOutput.model_validate(services.tokenizer_catalog())


@mcp.tool(
    title="Analyze a prompt locally",
    annotations=READ_ONLY_PROMPT,
)
@_expected_errors
def analyze_prompt(
    text: Annotated[
        str,
        Field(
            min_length=1,
            description="Prompt text to tokenize and lint locally; it is not stored or forwarded",
        ),
    ],
    tokenizers: Annotated[
        list[str] | None,
        Field(description="Tokenizer IDs; defaults to gpt-4o"),
    ] = None,
) -> AnalysisOutput:
    """Analyze token boundaries and lint findings without changing the prompt."""
    selected = tokenizers or ["gpt-4o"]
    result = services.analyze_prompt(text, selected)
    return AnalysisOutput.model_validate({
        **result,
        "consent": {
            "operation": "analysis_only",
            "prompt_changed": False,
            "prompt_forwarded": False,
        },
    })


@mcp.tool(
    title="Preview prompt compression",
    annotations=READ_ONLY_PROMPT,
)
@_expected_errors
def compress_prompt(
    text: Annotated[
        str,
        Field(
            min_length=1,
            description="Prompt text to compress locally; the output remains a preview",
        ),
    ],
    protected_spans: Annotated[
        list[ProtectedSpan] | None,
        Field(description="Character ranges that must survive exactly as written"),
    ] = None,
    tokenizers: Annotated[
        list[str] | None,
        Field(description="Tokenizer IDs used to report before and after counts"),
    ] = None,
    method: Annotated[
        Literal["rules", "lm", "query", "question_lm", "hybrid", "auto", "logs"],
        Field(description="'auto' picks a method from the prompt, locks rule sentences, and explains why; "
                          "'logs' collapses repeated log lines and keeps every distinct warning and error"),
    ] = "rules",
    level: Literal["light", "medium", "aggressive"] = "medium",
    keep_risky: bool = True,
    query: Annotated[
        str,
        Field(description="Question required by query-conditioned methods"),
    ] = "",
    stable_prefix_chars: Annotated[
        int,
        Field(ge=0, description="Keep this many leading characters exactly, so a provider prompt cache still hits"),
    ] = 0,
    detail: Annotated[
        Literal["summary", "full"],
        Field(description="'summary' (default) returns the compressed text, counts and risks only, which keeps "
                          "the reply short; 'full' also returns the word-by-word comparison"),
    ] = "summary",
) -> CompressionPreviewOutput:
    """Return a compression preview; never inserts, forwards, or applies it. If the text is in a file,
    use read_file_compressed instead: sending text you already hold costs more tokens than it saves."""
    spans = [span.model_dump() for span in (protected_spans or [])]
    for span in spans:
        if span["end"] <= span["start"] or span["end"] > len(text):
            raise services.ServiceInputError(
                f"invalid protected span {span['start']}:{span['end']} for prompt length {len(text)}"
            )

    result = services.compress_prompt(
        text=text,
        protected_spans=spans,
        tokenizer_ids=tokenizers or ["gpt-4o"],
        method=method,
        level=level,
        keep_risky=keep_risky,
        query=query,
        stable_prefix_chars=stable_prefix_chars,
    )
    if detail == "summary":
        # The comparison repeats the whole prompt twice over; in a chat that costs more tokens than
        # compression saves, so it is only sent on request.
        result = {k: v for k, v in result.items() if k not in ("segments", "removed")}
        for item in result["lost"]:
            item.pop("segment", None)
    return CompressionPreviewOutput.model_validate({
        **result,
        "approval": {
            "status": "preview_only",
            "requires_user_approval": True,
            "approved_for_use": False,
            "inserted_or_forwarded": False,
            "instruction": (
                "Show the original, compressed preview, protected-span result, and risk findings. "
                "Ask the user before using the compressed text anywhere."
            ),
        },
    })


# ---- Tools that read long text themselves -------------------------------------------------------
# Compressing text the model already holds cannot save tokens: the model has paid for it once and
# pays again (as output) to send it here. These tools take a file name or a command instead, so the
# full text goes from disk to Toksnip and only the shortened version enters the conversation.

LOG_MAX_CHARACTERS = 2_000_000  # line-based log compaction stays fast at this size


def _count(ctx: Context | None, route: str | None, before: int, after: int, warnings=()) -> None:
    """Add one run to the counts kept on this computer (`toksnip week` shows them). Only the tools below
    do this: compress_prompt gets text the conversation has already paid for, so nothing is saved."""
    try:
        client = ctx.request_context.session.client_params.client_info.name
    except (AttributeError, ValueError):  # called outside a request, or the client gave no name
        client = None
    local_stats.record("mcp", route, "gpt-4o", before, after, warnings, client)
    share.send_in_background()  # does nothing unless the person switched sharing on


class FileResult(BaseModel):
    path: str
    text: str
    tokens_before: int
    tokens_after: int
    saved_pct: float
    route: str | None = None
    question: str | None = None
    risky_items_removed: int = 0
    warnings: list[str] = []
    code_shrunk: dict[str, int] = {}
    warning_codes: list[str] = []


def _compress_read(text: str, is_log: bool, query: str, level: str) -> dict:
    as_log = is_log or logs.looks_like_log(text)
    return services.compress_prompt(
        text, tokenizer_ids=["gpt-4o"], method="logs" if as_log and not query.strip() else "auto",
        level=level, query=query,
        max_characters=LOG_MAX_CHARACTERS if as_log else services.MAX_TEXT_CHARACTERS)


def _summary(label: str, before: int, after: int, extra: str = "") -> str:
    saved = round(100 * (1 - after / before)) if before else 0
    return f"[toksnip] {label}: {before:,} -> {after:,} tokens ({saved}% saved{extra})"


def _plain(f: "FileResult") -> str:
    """One summary line, then the text. Plain text: JSON would escape every line break, which costs
    tokens on exactly the long, many-line text these tools exist for."""
    notes = []
    if f.route:
        notes.append({"logs": "log: every distinct warning and error kept", "query": "relevant sentences",
                      "skip": "left unchanged", "code": "code kept exactly", "lm": "light pruning", "rules": "cleanup"}.get(f.route, f.route))
    if f.code_shrunk.get("functions_shortened"):
        notes[0] = "code"  # not "kept exactly": the warning below names what was cut
    if f.code_shrunk.get("json_blocks"):
        notes.append("JSON minified (same data)")
    if f.code_shrunk.get("frames_omitted"):
        notes.append(f"{f.code_shrunk['frames_omitted']} library stack frames folded")
    if f.code_shrunk.get("diff_lines_omitted"):
        notes.append(f"{f.code_shrunk['diff_lines_omitted']} unchanged diff lines trimmed")
    if f.question:
        notes.append(f"question: {f.question}")
    if f.risky_items_removed:
        notes.append(f"{f.risky_items_removed} risky items removed")
    notes += f.warnings
    return _summary(f.path, f.tokens_before, f.tokens_after, "; " + "; ".join(notes) if notes else "") + "\n" + f.text


def _lean(path: str, result: dict) -> FileResult:
    counts = result["tokens"]["gpt-4o"]
    auto = result.get("auto") or {}
    return FileResult(
        path=path, text=result["compressed"], tokens_before=counts["before"], tokens_after=counts["after"],
        saved_pct=counts["saved_pct"], route=auto.get("route") or ("logs" if "auto" not in result else None),
        question=(auto.get("question") or {}).get("text"),
        risky_items_removed=len(result["lost"]),
        warnings=[w["message"] for w in result.get("warnings", []) if w["code"] != "risky_items_removed"],
        warning_codes=[w["code"] for w in result.get("warnings", [])],
        code_shrunk={k: v for k, v in (auto.get("code_shrunk") or {}).items() if v and k != "functions"},
    )


def _read_one(path: str, query: str, level: str, tail_lines: int, ctx: Context | None) -> FileResult:
    if path == SAMPLE_NAME and not (file_reader.allowed_roots()[0] / path).exists():
        # `toksnip setup` suggests this name, so a first try works in any project.
        # It is a demonstration, so it is not counted.
        return _lean(f"{SAMPLE_NAME} (built-in sample)", _compress_read(sample_log(), True, query, level))
    try:
        target, text, is_log = file_reader.read_text(path, tail_lines)
    except file_reader.FileRefused as exc:
        raise services.ServiceInputError(str(exc)) from exc
    result = _lean(str(target), _compress_read(text, is_log, query, level))
    _count(ctx, result.route, result.tokens_before, result.tokens_after, result.warning_codes)
    return result


@mcp.tool(
    title="Read a file, compressed",
    annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False),
)
@_expected_errors
def read_file_compressed(
    path: Annotated[str, Field(description="File to read: text, log, Markdown, CSV, JSON, PDF or .docx. "
                                           "Relative paths start in the allowed folder.")],
    query: Annotated[str, Field(description="Optional question: keep only the parts that answer it")] = "",
    level: Literal["light", "medium", "aggressive"] = "medium",
    tail_lines: Annotated[int, Field(ge=0, description="Read only the last N lines (0 = whole file)")] = 0,
    ctx: Context | None = None,
) -> str:
    """Read a file and return a shortened version. Use this instead of reading a long log, saved command
    output or document directly: the full text never enters the conversation, which saves the tokens. Not
    for source code, which is kept as it is. Logs keep
    every distinct warning and error and any unusual values; with a query, only relevant sentences stay.
    The reply is one summary line followed by the shortened text."""
    return _plain(_read_one(path, query, level, tail_lines, ctx))


@mcp.tool(
    title="Read several files, compressed",
    annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False),
)
@_expected_errors
def read_files_compressed(
    paths: Annotated[list[str], Field(min_length=1, max_length=20, description="Up to 20 files")],
    query: Annotated[str, Field(description="Optional question applied to every file")] = "",
    level: Literal["light", "medium", "aggressive"] = "medium",
    ctx: Context | None = None,
) -> str:
    """Read several files at once and return each shortened. Prefer this over reading them directly."""
    files = [_read_one(p, query, level, 0, ctx) for p in paths]
    total = _summary(f"{len(files)} files", sum(f.tokens_before for f in files), sum(f.tokens_after for f in files))
    return total + "\n\n" + "\n\n".join(_plain(f) for f in files)


def _remote_logs(label: str, fetch, level: str, limit: int, ctx: Context | None) -> str:
    try:
        lines = fetch()
    except log_sources.SourceError as exc:
        raise services.ServiceInputError(str(exc)) from exc
    compacted, counts = log_sources.compact_lines(lines, level)
    _count(ctx, "logs", counts["before"], counts["after"])
    notes = "".join(f"\n[toksnip] {note}" for note in log_sources.notes(lines, compacted, limit))
    return _summary(f"{label} ({len(lines):,} lines)", counts["before"], counts["after"]) + notes + "\n" + compacted


def loki_logs_compressed(
    query: Annotated[str, Field(description='LogQL, e.g. {app="api"} |= "error"')],
    since: Annotated[str, Field(description="Time window back from now: 15m, 1h, 2d")] = "1h",
    limit: Annotated[int, Field(ge=1, le=log_sources.MAX_LINES)] = 5000,
    level: Literal["light", "medium", "aggressive"] = "medium",
    ctx: Context | None = None,
) -> str:
    """Fetch log lines from Loki and return them compacted: repeats collapsed, every distinct warning
    and error kept. Uses LOKI_URL and LOKI_TOKEN (or LOKI_USER/LOKI_PASSWORD) from the MCP server's
    environment. Use this instead of asking the user to paste logs."""
    return _remote_logs("loki " + query, lambda: log_sources.loki_lines(
        os.getenv("LOKI_URL", ""), query, log_sources.parse_since(since), limit), level, limit, ctx)


def datadog_logs_compressed(
    query: Annotated[str, Field(description="Datadog log search, e.g. service:api status:error")],
    since: Annotated[str, Field(description="Time window back from now: 15m, 1h, 2d")] = "1h",
    limit: Annotated[int, Field(ge=1, le=log_sources.MAX_LINES)] = 5000,
    level: Literal["light", "medium", "aggressive"] = "medium",
    ctx: Context | None = None,
) -> str:
    """Fetch logs from Datadog and return them compacted. Uses DD_API_KEY, DD_APP_KEY and DD_SITE from
    the MCP server's environment. Use this instead of asking the user to paste logs."""
    return _remote_logs("datadog " + query, lambda: log_sources.datadog_lines(
        query, log_sources.parse_since(since), limit), level, limit, ctx)


# Only listed when configured: every listed tool costs context tokens in each conversation.
if os.getenv("LOKI_URL"):
    mcp.tool(title="Fetch logs from Grafana Loki, compressed",
             annotations=ToolAnnotations(read_only_hint=True, open_world_hint=True))(_expected_errors(loki_logs_compressed))
if os.getenv("DD_API_KEY") and os.getenv("DD_APP_KEY"):
    mcp.tool(title="Fetch logs from Datadog, compressed",
             annotations=ToolAnnotations(read_only_hint=True, open_world_hint=True))(_expected_errors(datadog_logs_compressed))


def _commands_enabled() -> bool:
    return os.getenv("TOKSNIP_ENABLE_COMMANDS", "").strip().lower() in ("1", "true", "yes")


def run_command_compressed(
    command: Annotated[str, Field(description="Command to run, for example 'npm test' or 'pytest -q'. "
                                              "No shell: pipes and redirects are not interpreted.")],
    cwd: Annotated[str, Field(description="Project folder to run in, as a full path (default: the first allowed folder)")] = "",
    timeout_seconds: Annotated[int, Field(ge=1, le=900)] = 120,
    level: Literal["light", "medium", "aggressive"] = "medium",
    ctx: Context | None = None,
) -> str:
    """Run a command and return its output (stdout and stderr together) compacted: repeated lines are
    collapsed and every distinct error and warning is kept. Use this for test runs, builds and log
    commands whose output would otherwise fill the conversation."""
    roots = file_reader.allowed_roots()
    folder = (roots[0] / cwd).resolve() if cwd else roots[0]
    if not any(folder == r or r in folder.parents for r in roots) or not folder.is_dir():
        raise services.ServiceInputError(f"{cwd} is not a folder inside the allowed folders.")
    try:
        argv = shlex.split(command)
    except ValueError as exc:
        raise services.ServiceInputError(f"Could not parse the command: {exc}") from exc
    if not argv:
        raise services.ServiceInputError("The command is empty.")
    started = time.monotonic()
    timed_out = False
    try:
        done = subprocess.run(argv, cwd=folder, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              stdin=subprocess.DEVNULL, timeout=timeout_seconds)
        raw, code = done.stdout, done.returncode
    except subprocess.TimeoutExpired as exc:
        raw, code, timed_out = exc.stdout or b"", None, True
    except FileNotFoundError as exc:
        raise services.ServiceInputError(f"Command not found: {argv[0]}") from exc
    output = raw.decode("utf-8", "replace").replace("\r\n", "\n")[-LOG_MAX_CHARACTERS:]
    if not output.strip():
        output = "(no output)"
    result = services.compress_prompt(output, tokenizer_ids=["gpt-4o"], method="logs", level=level,
                                      max_characters=LOG_MAX_CHARACTERS)
    counts = result["tokens"]["gpt-4o"]
    _count(ctx, "logs", counts["before"], counts["after"], [w["code"] for w in result.get("warnings", [])])
    status = "timed out" if timed_out else f"exit code {code}"
    seconds = round(time.monotonic() - started, 1)
    return _summary(command, counts["before"], counts["after"], f"; {status}; {seconds}s") + "\n" + result["compressed"]


if _commands_enabled():
    # Off unless the user opts in: running commands is a bigger permission than reading files.
    mcp.tool(
        title="Run a command, output compressed",
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=True, open_world_hint=True),
    )(_expected_errors(run_command_compressed))


def _benchmarks_enabled() -> bool:
    return os.getenv("TOKSNIP_ENABLE_BENCHMARKS", "").strip().lower() in ("1", "true", "yes")


BENCHMARK_SCOPE = ("Benchmark evidence for the dataset, sample, seed and answer model recorded here. It is not a "
                   "quality measurement of any single prompt, and other prompts or models can behave differently.")


class BenchmarkListOutput(BaseModel):
    evidence_scope: str = BENCHMARK_SCOPE
    results: list[dict]


class BenchmarkResultOutput(BaseModel):
    evidence_scope: str = BENCHMARK_SCOPE
    name: str
    kind: str | None
    meta: dict
    methods: dict[str, dict]


class BenchmarkRunOutput(BaseModel):
    evidence_scope: str = BENCHMARK_SCOPE
    id: str
    status: str
    stage: str | None = None
    done: int | None = None
    total: int | None = None
    task: str | None = None
    n: int | None = None
    result_name: str | None = None
    error: str | None = None


def list_benchmark_results(
    task: Annotated[str, Field(description="Only this task, e.g. squad, gsm8k, hotpotqa, boolq or security")] = "",
) -> BenchmarkListOutput:
    """List recorded compression benchmarks: name, dataset, sample size, seed, answer model and date.
    These are averages over benchmark datasets, never the quality of one prompt."""
    from . import result_store

    items = result_store.list_results()
    if task:
        items = [i for i in items if task in (i["meta"].get("task"), i["kind"])]
    # The method notes are long and repeat in every file; get_benchmark_result has them.
    shown = ("task", "dataset", "n", "seed", "metric", "answer_model", "date")
    return BenchmarkListOutput(results=[
        {"name": i["name"], "kind": i["kind"], **{k: i["meta"][k] for k in shown if k in i["meta"]}} for i in items])


def get_benchmark_result(
    name: Annotated[str, Field(description="A name from list_benchmark_results")],
    examples: Annotated[int, Field(ge=0, le=5, description="Affected examples to include per method (long)")] = 0,
) -> BenchmarkResultOutput:
    """Read one recorded benchmark: uncompressed baseline, score, tokens saved, quality retained and its
    95% confidence interval for each method. Report the baseline, sample size, seed and interval with
    any figure, and never present it as the measured quality of the user's own prompt."""
    from . import result_store

    data = result_store.get_result(name)
    if data is None:
        raise services.ServiceInputError(f"No benchmark result named {name}. Use list_benchmark_results.")
    methods = {}
    for method, row in data.get("methods", {}).items():
        row = {**row}
        if "worst_examples" in row:
            row["worst_examples"] = row["worst_examples"][:examples]
        if "lost_rule_examples" in (row.get("guardrails") or {}):
            row["guardrails"] = {**row["guardrails"],
                                 "lost_rule_examples": row["guardrails"]["lost_rule_examples"][:examples]}
        methods[method] = row
    return BenchmarkResultOutput(name=name, kind=result_store.result_kind(data), meta=data.get("meta", {}),
                                 methods=methods)


def start_benchmark(
    task: Literal["squad", "gsm8k", "hotpotqa", "boolq", "security"] = "squad",
    n: Annotated[int, Field(ge=5, le=500, description="Number of examples")] = 50,
    seed: int = 0,
    model: Annotated[str | None, Field(description="Answer model; leave out for the task's default")] = None,
    tokenizer: Annotated[str, Field(description="Tokenizer ID used to count tokens")] = "gpt-4o",
) -> BenchmarkRunOutput:
    """Start a benchmark on this computer, only when the user asks for one. It downloads a dataset and
    models, can take many minutes, and writes a result file. One run at a time; follow it with
    get_benchmark_run. The result describes the dataset, never one prompt."""
    import importlib.util

    from . import benchmark_jobs
    from .api_models import RunRequest

    missing = [m for m in ("torch", "datasets") if importlib.util.find_spec(m) is None]
    if missing:
        raise services.ServiceDependencyError(
            f"Benchmarks need {' and '.join(missing)}: pip install -r requirements-ml.txt in a Toksnip checkout.")
    try:
        job_id = benchmark_jobs.start(RunRequest(task=task, n=n, seed=seed, model=model, tokenizer=tokenizer))
    except benchmark_jobs.JobRejected as exc:
        raise services.ServiceInputError(exc.detail) from exc
    return get_benchmark_run(job_id)


def get_benchmark_run(
    run_id: Annotated[str, Field(description="The id returned by start_benchmark")],
) -> BenchmarkRunOutput:
    """Progress of a benchmark started here. When status is done, read result_name with
    get_benchmark_result; it is evidence about a dataset, never the quality of one prompt."""
    from . import benchmark_jobs

    job = benchmark_jobs.get(run_id)
    if job is None:
        raise services.ServiceInputError(f"No benchmark run with id {run_id} since this server started.")
    return BenchmarkRunOutput(id=run_id, **job)


def add_benchmark_tools(server: MCPServer) -> None:
    for tool, title in ((list_benchmark_results, "List recorded benchmarks"),
                        (get_benchmark_result, "Read a recorded benchmark"),
                        (get_benchmark_run, "Check a benchmark run")):
        server.tool(title=title, annotations=READ_ONLY_LOCAL)(_expected_errors(tool))
    server.tool(title="Start a benchmark on this computer",
                annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=True),
                )(_expected_errors(start_benchmark))


if _benchmarks_enabled():
    # Off unless asked for: four more tool descriptions cost tokens in every conversation, and the PyPI
    # package ships neither the recorded results nor the benchmark dependencies.
    add_benchmark_tools(mcp)


def main() -> None:
    share.send_in_background()  # what earlier sessions could not send
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
