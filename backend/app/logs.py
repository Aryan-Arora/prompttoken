"""Compact logs and error dumps by collapsing repetition. No model, no network.

Pass mark, written before measuring on any real log set:
  * 100% of distinct warning and error messages are still present (two messages are the same only if
    they differ in timestamps, ids and addresses; a different status code or count is a different
    message);
  * at least 30% of tokens saved on at least half of the real log sets tried, at medium.
Whether an AI debugs as well from the compacted log is a separate, later test.

Levels
  light       collapse lines that repeat exactly (ignoring timestamps), and repeated blocks
  medium      also collapse neighbouring routine lines that differ only in values
  aggressive  also keep only the first two of each routine line shape anywhere in the log
Lines that look like warnings, errors or stack frames are never collapsed unless they repeat exactly.
"""
import re

LEVELS = ("light", "medium", "aggressive")

_IMPORTANT = re.compile(
    r"error|exception|fail|fatal|panic|warn|critical|severe|denied|refused|timeout|timed out|"
    r"traceback|caused by|segfault|abort|killed|unable|cannot|can't|invalid|unexpected|"
    r"^\s*at\s+\S|^\s*File \"",
    re.I,
)
_VOLATILE = [
    # dates and times in the common shapes
    r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?",
    r"\b(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)?\s*(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2}\s+"
    r"\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:\s+\d{4})?",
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
    return bool(_IMPORTANT.search(line))


def message_key(line):
    """The line with only timestamps, ids and addresses masked: what makes two messages 'the same'."""
    return _VOLATILE_RE.sub("<*>", line).strip()


def shape(line):
    """The message key with every number masked too, for routine lines."""
    return _NUMBER.sub("<n>", message_key(line))


def _keys(lines, level):
    return [message_key(x) if level == "light" or is_important(x) else shape(x) for x in lines]


def _collapse_blocks(lines, keys, max_period=40):
    """Replace back-to-back repeats of a block (one line or many) with the first copy and a count."""
    out, i, n = [], 0, len(lines)
    while i < n:
        best_period, best_reps = 0, 1
        for period in range(1, min(max_period, (n - i) // 2) + 1):
            reps = 1
            while keys[i + reps * period:i + (reps + 1) * period] == keys[i:i + period]:
                reps += 1
            # worth it only if it removes more lines than the marker adds
            if reps > 1 and (reps - 1) * period > best_period * (best_reps - 1) and (reps - 1) * period > 1:
                best_period, best_reps = period, reps
        if not best_period:
            out.append(lines[i])
            i += 1
            continue
        end = i + best_period * best_reps
        out.extend(lines[i:i + best_period])
        what = "line" if best_period == 1 else f"{best_period}-line block"
        exact = all(message_key(lines[j]) == message_key(lines[i + (j - i) % best_period]) for j in range(i, end))
        kind = "repeated" if exact else "similar"
        out.append(f"[... previous {what} {kind} {best_reps - 1} more times ...]")
        if not exact:
            out.extend(lines[end - best_period:end])  # the last copy shows where the values ended up
        i = end
    return out


def _thin_routine(lines, keep=2):
    seen, out, skipped = {}, [], 0

    def flush():
        nonlocal skipped
        if skipped:
            out.append(f"[... {skipped} routine lines omitted ...]")
            skipped = 0

    for line in lines:
        if not line.startswith("[... ") and not is_important(line):
            key = shape(line)
            seen[key] = seen.get(key, 0) + 1
            if seen[key] > keep:
                skipped += 1
                continue
        flush()
        out.append(line)
    flush()
    return out


def compact(text, level="medium"):
    if level not in LEVELS:
        raise ValueError(f"level must be one of {LEVELS}")
    lines = text.splitlines()
    out = _collapse_blocks(lines, _keys(lines, level))
    if level == "aggressive":
        out = _thin_routine(out)
    result = "\n".join(out) + ("\n" if text.endswith("\n") else "")
    return result if len(result) < len(text) else text


def missing_messages(original, compacted):
    """Distinct warning or error messages present before and absent after (should be none)."""
    kept = {message_key(x) for x in compacted.splitlines()}
    return sorted({message_key(x) for x in original.splitlines() if is_important(x)} - kept)
