"""Compact logs and error dumps by collapsing repetition. No model, no network.

Pass mark, written before measuring on any real log set:
  * 100% of distinct warning and error messages are still present (two messages are the same only if
    they differ in timestamps, ids and addresses; a different status code or count is a different
    message);
  * at least 30% of tokens saved on at least half of the real log sets tried, at medium.
Whether an AI debugs as well from the compacted log is a separate, later test.

Levels
  light       collapse back-to-back runs of lines (or blocks) that repeat, or differ only in values;
              the first and last line of each run, unusual values and the lines around warnings and
              errors are kept as written
  medium      also, between two warnings or errors, keep only the first two of each routine line
              shape, wherever they are
  aggressive  keep only the first two of each routine line shape in the whole log
Lines that look like warnings, errors or stack frames are never collapsed unless they repeat exactly,
and at medium and aggressive the three lines before and after each one are kept as context.

Unusual values (added 2026-12-11). Medium and aggressive used to drop a routine line whose value
was the clue: one request taking 40 s among requests taking 50 ms, or one status=503 among
status=200. Such lines are now kept as written:
  * spike: a value at least 10 times the median of the same slot in lines of the same shape;
  * rare: a value seen in at most 2% of those lines, in a slot with at most 5 distinct values.
A slot where more than 2% of lines would qualify is treated as naturally spread out (ids, counters,
byte offsets) and keeps nothing. Groups need at least 10 lines.
Pass mark, written before measuring: on the planted "outlier" cases of app/logs_debug.py, the answer
is still in the medium output in at least 90% of cases; the LogHub medium saving drops by at most 5
points on average; still no distinct warning or error message lost.

Light that saves something (added 2026-12-12). Light used to collapse only exact repeats and saved
0-1% on 5 of the 8 LogHub samples. It now also collapses back-to-back look-alike lines, keeping the
first and the last of each run. Pass mark, set after one look at a prototype on the same samples (so
it is not a clean held-out test): at light, at least 5% saved on at least half of the 8 samples; no
distinct warning or error message lost; on the planted cases of app/logs_outliers.py at least 95% of
clue lines kept; light never saves more than medium on any sample.

Markers are short because they are paid for in tokens: "[N lines omitted]", "[repeated N more
times]", "[last K lines repeated N more times]", and for runs whose values differ (the last copy is
shown after the note) "[N similar lines omitted]" or "[N similar K-line blocks omitted]".
"""
import re

from . import compressor, lm_pruner

LEVELS = ("light", "medium", "aggressive")
CONTEXT = 3  # lines kept either side of a warning or error

_IMPORTANT = re.compile(
    r"error|exception|fail|fatal|panic|warn|critical|severe|denied|refused|timeout|timed out|"
    r"traceback|caused by|segfault|abort|killed|unable|cannot|can't|invalid|unexpected|"
    r"^\s*at\s+\S|^\s*File \"|"
    # severities written as a field: level=err (syslog names), "level":50 (pino: 40 warn, 50 error, 60 fatal)
    r"\b(?:level|lvl|severity)\"?\s*[=:]\s*\"?(?:err|crit|alert|emerg)\b|\"level\"\s*:\s*[456]0\b",
    re.I,
)
_KLOG_BAD = re.compile(r"^[WEF]\d{4}\s+\d{2}:\d{2}:\d{2}")  # Kubernetes components: W1220 10:02:11.1 ...
# A request with its answer: 'GET /v1/orders 200 in 40ms' or '"GET /v1/orders HTTP/1.1" 200 512'.
_HTTP = re.compile(r"\b(?:GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\s+/\S*(?:\s+HTTP/[\d.]+)?\"?\s+([1-5]\d\d)\b")
_FRAME = re.compile(r"^\s*(?:at\s+\S|File \")")
_VOLATILE = [
    # dates and times in the common shapes
    r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?",
    r"\b(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)?\s*(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2}\s+"
    r"\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:\s+\d{4})?",
    r"\b\d{2}/(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)/\d{4}:\d{2}:\d{2}:\d{2}(?:\s+[+-]\d{4})?",
    r"\b\d{2}:\d{2}:\d{2}(?:[.,]\d+)?\b",
    r"\b\d{6}\s+\d{6}\b",
    # ids and addresses
    r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",
    r"\b0x[0-9a-fA-F]+\b",
    r"\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{12,}\b",
]
_VOLATILE_RE = re.compile("|".join(_VOLATILE))
_NUMBER = re.compile(r"\d+(?:\.\d+)*")


def is_important(line):
    if _PASSING.search(line) and not _FAILING.search(line):
        # a passing test is routine whatever its name says ("test_rejects_invalid_token PASSED")
        return False
    if _IMPORTANT.search(line) or _KLOG_BAD.search(line):
        return True
    answer = _HTTP.search(line)  # a server error is an error even when the line never says so
    return bool(answer and answer.group(1).startswith("5"))


def message_key(line):
    """The line with only timestamps, ids and addresses masked: what makes two messages 'the same'."""
    return _VOLATILE_RE.sub("<*>", line).strip()


# Passing-test lines (pytest -v, Jest, Go, cargo) are each unique by test name, so they never repeat;
# they all mean the same thing, so they share one shape and collapse like routine lines. Failures
# match _IMPORTANT and are always kept.
_PASSING = re.compile(r"\bPASS(?:ED)?\b|[✓✔]|^\s*ok\s+\S|\.\.\. ok$|\btest \S+ \.\.\. ok\b")
_TEST_START = re.compile(r"=== (?:RUN|PAUSE|CONT) ")  # go test -v
_FAILING = re.compile(r"\b(?:FAIL(?:ED|URE)?|ERROR|ERRORED)\b|[✕✗×]")


def shape(line):
    """The message key with every number masked too, for routine lines. The status of an HTTP request
    stays part of it, so a run of 404s is never folded into the 200s around it."""
    answer = _HTTP.search(line)
    return _masked(line) + (f" status={answer.group(1)}" if answer else "")


def _masked(line):
    if _PASSING.search(line) and not is_important(line):
        return "<passing test>"
    if _TEST_START.match(line):
        return "<test started>"
    return _NUMBER.sub("<n>", message_key(line))


def _keys(lines, level, locked=(), exact=()):
    """What makes two lines 'the same' for collapsing. Locked lines match nothing; lines in `exact`
    (context around errors) match only exact repeats."""
    return [("locked", i) if i in locked
            else message_key(x) if i in exact or is_important(x) else shape(x)
            for i, x in enumerate(lines)]


def _collapse_blocks(lines, keys, max_period=40):
    """Replace back-to-back repeats of a block (one line or many) with the first copy and a count.
    Returns (original line index, text) pairs; added markers have index None."""
    out, i, n = [], 0, len(lines)
    while i < n:
        best_period, best_reps = 0, 1
        for period in range(1, min(max_period, (n - i) // 2) + 1):
            if keys[i + period] != keys[i]:
                continue
            reps = 1
            while keys[i + reps * period:i + (reps + 1) * period] == keys[i:i + period]:
                reps += 1
            # worth it only if it removes more lines than the marker adds
            if reps > 1 and (reps - 1) * period > best_period * (best_reps - 1) and (reps - 1) * period > 1:
                best_period, best_reps = period, reps
        if not best_period:
            out.append((i, lines[i]))
            i += 1
            continue
        end = i + best_period * best_reps
        exact = all(message_key(lines[j]) == message_key(lines[i + (j - i) % best_period]) for j in range(i, end))
        if not exact and best_reps < 3:  # first and last copy are both shown, so nothing would be saved
            out.extend((j, lines[j]) for j in range(i, end))
            i = end
            continue
        out.extend((j, lines[j]) for j in range(i, i + best_period))
        out.append((None, marker(best_period, best_reps - 1, exact)))
        if not exact:
            out.extend((j, lines[j]) for j in range(end - best_period, end))  # shows where values ended up
        i = end
    return out


def marker(period, more, exact):
    """The note left where `more` further copies were collapsed. After a run whose values differ, the
    last copy is shown again below the note, so the note counts only the copies hidden."""
    if exact:
        return f"[repeated {more} more times]" if period == 1 else f"[last {period} lines repeated {more} more times]"
    hidden = more - 1
    return f"[{hidden} similar lines omitted]" if period == 1 else f"[{hidden} similar {period}-line blocks omitted]"


def _thin_routine(items, locked=(), keep=2, per_stretch=False):
    seen, out, skipped = {}, [], 0

    def flush():
        nonlocal skipped
        if skipped:
            out.append((None, f"[{skipped} lines omitted]"))
            skipped = 0

    for index, line in items:
        if per_stretch and index is not None and is_important(line):
            seen.clear()
        if index is not None and index not in locked and not is_important(line):
            key = shape(line)
            seen[key] = seen.get(key, 0) + 1
            if seen[key] > keep:
                skipped += 1
                continue
        flush()
        out.append((index, line))
    flush()
    return out


SPIKE_FACTOR = 10
RARE_SHARE = 0.02
RARE_MAX_DISTINCT = 5
MIN_GROUP = 10


def _value(token):
    try:
        return float(token)
    except ValueError:
        return None  # versions and dotted addresses are not quantities


def unusual_lines(lines):
    """Indexes of routine lines carrying a spike or a rare value for their shape (see module doc)."""
    groups = {}
    for i, line in enumerate(lines):
        if line.strip() and not is_important(line):
            groups.setdefault(_masked(line), []).append(i)
    keep = set()
    for members in groups.values():
        if len(members) < MIN_GROUP:
            continue
        rows = [_NUMBER.findall(message_key(lines[i])) for i in members]
        allowed = max(1, int(RARE_SHARE * len(members)))
        for slot in range(min(len(r) for r in rows)):
            values = [_value(r[slot]) for r in rows]
            if any(v is None for v in values):
                continue
            ordered = sorted(values)
            median = ordered[len(ordered) // 2]
            spikes = [i for i, v in zip(members, values) if v >= SPIKE_FACTOR * max(median, 1)]
            if 0 < len(spikes) <= allowed:
                keep.update(spikes)
            counts = {}
            for v in values:
                counts[v] = counts.get(v, 0) + 1
            if len(counts) <= RARE_MAX_DISTINCT:
                rare = [i for i, v in zip(members, values) if counts[v] <= allowed]
                if 0 < len(rare) <= allowed:
                    keep.update(rare)
    return keep


def _compact_items(lines, level, locked=()):
    if level not in LEVELS:
        raise ValueError(f"level must be one of {LEVELS}")
    locked = set(locked) | unusual_lines(lines)
    context = {j for i, line in enumerate(lines) if is_important(line)
               for j in range(i - CONTEXT, i + CONTEXT + 1)} | locked
    out = _collapse_blocks(lines, _keys(lines, level, locked, exact=context))
    if level == "light":
        return out
    return _thin_routine(out, context, per_stretch=level == "medium")


def compact(text, level="medium"):
    result = "\n".join(line for _, line in _compact_items(text.split("\n"), level))
    return result if len(result) < len(text) else text


def preview(text, level="medium", protected_spans=()):
    """The same reply shape as the other compressors, with a line-by-line diff (a word diff is far too
    slow for thousands of lines). Lines touching a protected span are never collapsed."""
    spans = compressor._merge_spans([(s["start"], s["end"]) for s in protected_spans], len(text))
    lines = text.split("\n")
    locked, pos = set(), 0
    for i, line in enumerate(lines):
        if lm_pruner._overlaps(pos, pos + len(line) + 1, spans):
            locked.add(i)
        pos += len(line) + 1
    items = _compact_items(lines, level, locked)
    compressed = "\n".join(line for _, line in items)
    stats = compressor.protected_stats(text, spans, compressed)
    if len(compressed) >= len(text) or stats["intact"] != stats["total"] or missing_messages(text, compressed):
        compressed, items = text, list(enumerate(lines))
        stats = compressor.protected_stats(text, spans, compressed)

    segments, removed, cursor = [], [], 0

    def add(kind, chunk):
        if segments and segments[-1]["kind"] == kind:
            segments[-1]["text"] += chunk
        else:
            segments.append({"kind": kind, "text": chunk})

    for index, line in [*items, (len(lines), None)]:
        if index is not None and index > cursor:
            gone = "\n".join(lines[cursor:index])
            add("removed", gone + "\n")
            removed.append(gone.strip())
        if line is None:
            break
        add("added" if index is None else "kept", line + "\n")
        if index is not None:
            cursor = index + 1
    return {"compressed": compressed, "segments": segments, "removed": removed, "protected": stats}


# A log line carries a timestamp or a level near its start, or is part of a stack trace.
_MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
_LOG_LINE = re.compile(
    r"^.{0,100}?(?:\d{4}[-./]\d{2}[-./]\d{2}[T _-]\d{2}[:.]\d{2}[:.]\d{2}|\b" + _MONTH + r"\s+\d{1,2}\s+\d{2}:\d{2}:\d{2}"
    r"|\b\d{2}/\d{2}/\d{2}\s+\d{2}:\d{2}:\d{2}|\b\d{6}\s+\d{6}\b)"
    r"|^\s*\[?\d{2}:\d{2}:\d{2}|^\s*(?:at\s+[\w$.<>]+\(|File \"|Traceback )"
    r"|^.{0,100}?\b(?:INFO|DEBUG|WARN|WARNING|ERROR|TRACE|FATAL)\b"
    # web servers: [20/Dec/2026:10:02:11 +0000]; Kubernetes components: I1220 10:02:11.123456
    r"|^.{0,300}?\b\d{2}/" + _MONTH + r"/\d{4}:\d{2}:\d{2}:\d{2}|^[IWEF]\d{4}\s+\d{2}:\d{2}:\d{2}"
    # a severity field near the start: level=info, "status":"error", "level":30. Not on lines that end in
    # a comma: those are rows of one JSON document, which is data and must stay whole
    r"|^(?!.*,\s*$).{0,300}?(?i:\b(?:level|lvl|severity|status|levelname)\"?\s*[=:]\s*\"?"
    r"(?:trace|debug|info|notice|warn|warning|err|error|crit|critical|fatal)\b)"
    r"|^.{0,300}?\"level\"\s*:\s*[1-6]0\b"
    r"|^.{0,100}?" + _HTTP.pattern
)


_ANSI = re.compile(r"(?:\x1b|\^\[)\[[0-9;?]*[ -/]*[@-~]")


def is_log_line(line):
    return bool(_LOG_LINE.search(line) or _TOOL_LINE.search(line))


def looks_like_log(text):
    lines = [x for x in _ANSI.sub("", text).split("\n") if x.strip()]
    return len(lines) >= 8 and sum(bool(_LOG_LINE.search(x)) for x in lines) >= 0.5 * len(lines)


def missing_messages(original, compacted):
    """Distinct warning or error messages present before and absent after (should be none)."""
    kept = {message_key(x) for x in compacted.split("\n")}
    return sorted({message_key(x) for x in original.split("\n") if is_important(x)} - kept)


def error_check(original, compacted, reformatted=False):
    """{"found", "kept"}: how many different warning and error messages the original has, and how many
    of them are still in the compacted text. Counted on the two texts, not assumed from the rules above.

    Stack frames are left out of the count: folded library frames are reported separately. Pass
    reformatted=True when JSON inside the log was minified, so spacing does not count as a loss."""
    found = {message_key(x) for x in original.split("\n") if is_important(x) and not _FRAME.search(x)}
    missing = found - {message_key(x) for x in compacted.split("\n")}
    if missing and reformatted:
        squeezed = re.sub(r"\s+", "", message_key(compacted))
        missing = {x for x in missing if re.sub(r"\s+", "", x) not in squeezed}
    return {"found": len(found), "kept": len(found) - len(missing)}


# Test runners and build tools print no timestamps, so their output misses looks_like_log; these are
# the lines that give them away. Source code that defines tests ("def test_x():") does not match.
_TOOL_LINE = re.compile(
    r"::\S+ (?:PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS)\b"                     # pytest -v
    r"|^={3,} .*(?:test session starts|passed|failed|error|no tests ran).* ={3,}$"
    r"|^\s*(?:PASS|FAIL) +(?:\S+ +)*?\S+\.(?:js|jsx|ts|tsx|mjs|cjs)\b"        # jest / vitest suites
    r"|^\s*[✓✔✕✗×]\s+\S+\.(?:js|jsx|ts|tsx|mjs|cjs)\b|^\s+[✓✔✕✗×] \S"                                                          # jest / vitest / mocha
    r"|^=== (?:RUN|PAUSE|CONT) |^--- (?:PASS|FAIL|SKIP): |^(?:ok|FAIL)\s+\S+\s+[\d.]+s$"  # go test
    r"|^test \S+ \.\.\. (?:ok|FAILED|ignored)$|^running \d+ tests?$"             # cargo test
    r"|^npm (?:WARN|ERR!|error|warn) |^\[(?:INFO|WARNING|ERROR)\] |^> Task :"   # npm, maven, gradle
    r"|\berror TS\d+:|^\S+\.\w+:\d+:\d+: (?:error|warning|note):"                # tsc, gcc / clang
    r"|^(?:warning|error)(?:\[\w+\])?: |^\s+--> \S+:\d+:\d+$"                   # rustc / cargo
    r"|^\s*(?:Collecting \S|Downloading \S|Using cached \S|Requirement already satisfied:|Successfully"
    r" (?:installed|built) |Building wheels? for |Installing (?:build|backend|collected)|Getting requirements"
    r" to build|Preparing metadata|ERROR: |error: subprocess-exited-with-error)"              # pip
    r"|^CMake (?:Error|Warning)\b|^-- (?:The \w+ compiler|Detecting|Check|Looking for|Configuring|"
    r"Generating|Build files)"                                                                # cmake
    r"|^\s*(?:Tests|Test Suites|Snapshots|Time):\s+\d"                                      # jest summary
    r"|^##\[(?:group|endgroup|error|warning|notice|debug)\]|^\[command\]|^shell: \S|^env:$"  # GitHub Actions
    r"|^\S+ (?:build|test|lint|typecheck|dev)(?:\$ |: )"                                    # pnpm -r workspaces
)


def looks_like_tool_output(text):
    """Test-runner or build output: at least 8 lines, at least 30% of them tool lines."""
    lines = [x for x in _ANSI.sub("", text).split("\n") if x.strip()]
    return len(lines) >= 8 and sum(bool(_TOOL_LINE.search(x)) for x in lines) >= 0.3 * len(lines)
