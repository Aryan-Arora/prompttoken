"""Find code in a prompt, so compression can leave it byte-for-byte alone.

Sentence ranking and word pruning are built for prose. Run on code they delete statements and
break syntax (seen 2026-12-19: a pasted Python file came back unparseable, with the buggy function
removed). Everything this module marks is locked like a protected span.

What counts as code:
  - fenced blocks (``` or ~~~), including an unclosed fence that runs to the end
  - inline `code`
  - runs of two or more lines that look like code: statements, braces, tags, decorators,
    tracebacks, diffs and JSON

Marking too much only means less is compressed; marking too little breaks code. So the line test
leans towards "code" for anything with clear code syntax, and prose sentences (capitalised, ending
in . ! or ?) do not match.
"""
import re

_FENCE = re.compile(r"^[ \t]*(`{3,}(?!`)|~{3,}(?=[A-Za-z]))[^\n]*\n.*?(?:^[ \t]*\1|\Z)", re.S | re.M)
_INLINE = re.compile(r"(?<!`)`[^`\n]+`(?!`)")

_CODE_PATTERNS = [
    r"^\s*(?:async\s+)?def\s+\w+\s*\(.*$",
    r"^\s*class\s+\w+.*[:{]\s*$",
    r"^\s*(?:import\s+[\w.]+|from\s+[\w.]+\s+import\s)",
    r"^\s*import\s+(?:[{*\"']|\w+\s*,|\w+\s+from\s)",
    r"^\s*(?:if|elif|while|for|with|try|except|else|finally|match|case)\b[^.!?]*:\s*(?:#.*)?$",
    r"^\s*(?:if|elif|while|for|with)\s+[\w(\[\"'.][^\n]*\)\s*:\s*(?:#.*)?$",  # if os.getenv('X'):
    r"^\s*(?:if|for|while|switch|catch)\s*\(",
    r"^\s*}?\s*else\b",
    r"^\s*(?:return|raise|yield|await|throw|break|continue|pass)\b[^.!?]*$",
    r"^\s*(?:raise|throw)\s+(?:new\s+)?[A-Z]\w*(?:\.\w+)*\(",
    r"^\t+\S",  # tab-indented: Makefile recipes, Go, pasted terminal output
    r"^[a-z_.%$][\w.%/$()-]*(?:\s+[\w.%/$()-]+)*\s*:{1,2}(?:\s+[\w.%/$()-]+)*\s*(?:##.*)?$",  # Makefile targets
    r"^\s*(?:const|let|var)\s+[\w{\[][^=]*=",
    r"^\s*(?:export\s+(?:default|const|function|class|async|interface|type|\{)|module\.exports)",
    r"^\s*(?:async\s+)?function\s*\*?\s*\w*\s*\(",
    r"^\s*(?:public|private|protected|static|interface|package|func|fn|pub|impl|struct|enum|using|namespace)\s+[\w<]",
    r"^\s*#\s*(?:include|define|ifdef|ifndef|endif|pragma)\b",
    r"^\s*@\w[\w.]*(?:\(.*\))?\s*$",
    r"^\s*</?[A-Za-z][\w.:-]*(?:\s[^>]*)?/?>",
    r"^\s*/?>\s*$",
    r"^\s*[\]\)\}]+[\]\)\};,]*\s*$",
    r"^\s*[\[\{]\s*$",
    r"[{(\[]\s*$",
    r"[\w$\]]\([^;]*\)\s*;\s*(?://.*)?$",
    r"\s(?:[-+*/%|&]?=)\s[^;]*;\s*(?://.*)?$",
    r"=>|===|!==|&&|\|\||->|::|\+\+|--\s*$",
    r"^\s*[A-Za-z_][\w.\[\]'\"]*\s*(?:[-+*/%|&]|//|\*\*)?=\s*[^=\s]",
    r"^\s*[A-Za-z_][\w.]*\([^)]*\)\s*;?\s*$",
    r"^\s*\"[^\"\n]+\"\s*:\s*",
    r"^\s*(?://|/\*|\*/)",
    r"^\s+#",
    r"^\s*(?:SELECT|INSERT|UPDATE|DELETE|CREATE|ALTER|DROP|WITH|FROM|WHERE|JOIN|GROUP BY|ORDER BY)\s",
    # tracebacks and compiler/runtime errors
    r"^Traceback \(most recent call last\):",
    r"^\s+File \".*\", line \d+",
    r"^\s+at [\w$.<>]+ \(.*:\d+:\d+\)|^\s+at .*:\d+:\d+$",
    r"^[\w.]*(?:Error|Exception|Warning)(?::|$)",
    r"^\s*\^+\s*$",
    # pytest: "app/router.py:47: in choose", "E   IndexError: ..." and the ^^^ or ~~~ marker line
    r"^\S+\.py:\d+: (?:in \S+|[A-Z]\w*(?:Error|Exception|Exit|Interrupt)?)$",
    r"^E {2,}\S|^E$",
    r"^\s*[~^]+[~^ ]*$",
    r"^_{1,} ?(?:ERROR at \w+ of )?test\w*[^\n]* _+$",
    # IPython / Jupyter tracebacks
    r"Traceback \(most recent call last\)",
    r"^-*> ?\d+\s",
    r"^Cell In\s?\[\d+\], line \d+",
    r"^File [^\n]+:\d+, in \S+",
    # diffs
    r"^(?:diff --git |index [0-9a-f]+\.\.|--- |\+\+\+ |@@ )",
    r"^(?:(?:new|deleted) file mode|old mode|new mode|similarity index|dissimilarity index|rename from|rename to|copy from|copy to) ",
    r"^Binary files .* differ$|^\\ No newline at end of file$",
]
_CODE_LINE = re.compile("|".join(_CODE_PATTERNS))
_STRONG = re.compile("|".join([
    r"Traceback \(most recent call last\)",
    r"^(?:(?:new|deleted) file mode|similarity index|rename from|rename to) ",
    r"^\s+File \".*\", line \d+",
    r"^[\w.]*(?:Error|Exception|Warning)(?::|$)",
    r"^(?:diff --git |index [0-9a-f]+\.\.|--- |\+\+\+ |@@ )",
]))
_TRIPLE = re.compile(r"(\"\"\"|''')[\s\S]*?(?:\1|\Z)")
_SENTENCE = re.compile(r"^\s*[A-Z][^{};=<>]*[.!?]\s*$")
_DIFF_LINE = re.compile(r"^[+-](?![+-]{2}\s)")
_ANSI = re.compile(r"(?:\x1b|\^\[)\[[0-9;?]*[ -/]*[@-~]")
_COMMENT = re.compile(r"^\s*(?:#|//|/\*|\*)")


# Some patterns take time that grows with the square of the line, so a very long line is judged by its ends.
_LINE_HEAD, _LINE_TAIL = 1500, 500


def _is_code(line, in_block=False):
    if len(line) > _LINE_HEAD + _LINE_TAIL:
        line = line[:_LINE_HEAD] + line[-_LINE_TAIL:]
    line = _ANSI.sub("", line)  # terminal colours, as in pasted CI output
    if in_block and line == " ":
        return True  # a diff's context line for an empty line: dropping its space breaks the patch
    if not line.strip():
        return False
    if _STRONG.search(line):
        return True
    if _SENTENCE.match(line) and not line.lstrip().startswith(("#", "//", "*")):
        return False
    if _CODE_LINE.search(line):
        return True
    if in_block and (line[:1] in (" ", "\t") or _DIFF_LINE.match(line) or line.startswith(("#", "//")) or line.lstrip().startswith("* ")):
        # inside a block, indented lines and diff +/- lines belong to it
        return True
    return False


def _line_blocks(text):
    """(start, end) of runs of at least two code lines; blank lines inside a run are kept in it."""
    spans, offset = [], 0
    lines = text.split("\n")
    starts = []
    for line in lines:
        starts.append(offset)
        offset += len(line) + 1
    i = 0
    while i < len(lines):
        if not _is_code(lines[i]):
            i += 1
            continue
        j, count, last = i, 0, i
        while j < len(lines):
            if _is_code(lines[j], in_block=True):
                count, last = count + 1, j
            elif lines[j].strip():
                break
            j += 1
        if count >= 2:
            # Comment lines just above the code (a licence header, a note on the next function)
            # belong to it; blank lines between them are kept with them.
            first, k = i, i - 1
            while k >= 0 and (not lines[k].strip() or _COMMENT.match(lines[k])):
                if lines[k].strip():
                    first = k
                k -= 1
            end = starts[last] + len(lines[last])
            spans.append((starts[first], end))
        i = last + 1
    return spans


_DIFF_START = re.compile(r"^diff --git |^--- \S[^\n]*\n\+\+\+ \S", re.M)
_DIFF_BODY = re.compile(
    r"^(?:$|[ +\-\\]|@@ |diff --git |index [0-9a-f]|(?:new|deleted) file mode |old mode |new mode |"
    r"similarity index |dissimilarity index |rename from |rename to |copy from |copy to |Binary files )")


def diff_blocks(text):
    """Whole unified diffs, from `diff --git` (or a ---/+++ pair) to the last line that fits diff
    syntax. Every line in a patch matters to `git apply`, whatever language the changed file is in,
    so prose added to a Markdown file or SQL in a migration is code here."""
    spans, pos = [], 0
    while True:
        m = _DIFF_START.search(text, pos)
        if not m:
            return spans
        start = end = m.start()
        line_start = start
        while line_start < len(text):
            nl = text.find("\n", line_start)
            line_end = len(text) if nl < 0 else nl
            line = text[line_start:line_end]
            if not _DIFF_BODY.match(line) and line_start != start:
                break
            if line.strip() or line == " ":
                end = line_end
            line_start = line_end + 1
        spans.append((start, end))
        pos = max(end, start + 1)


def _neighbour_is_code(text, start, end):
    """Is the nearest non-blank line before `start` or after `end` code?"""
    before = [x for x in text[:start].split("\n")[:-1] if x.strip()]
    after_text = text[end:]
    after = [x for x in after_text.split("\n")[1:] if x.strip()]
    return bool((before and _is_code(before[-1])) or (after and _is_code(after[0])))


def _docstrings(text):
    """Triple-quoted strings next to code (docstrings). Triple quotes around a document in an
    ordinary prompt ('Summarize this: \"\"\"...\"\"\"') are delimiters, not code."""
    return [(m.start(), m.end()) for m in _TRIPLE.finditer(text) if _neighbour_is_code(text, m.start(), m.end())]


def _merge(spans):
    out = []
    for s, e in sorted(spans):
        if out and s <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], e))
        else:
            out.append((s, e))
    return out


def find_code_spans(text):
    """Character spans of code in `text`, merged and sorted, as [{"start", "end"}]."""
    spans = [(m.start(), m.end()) for m in _FENCE.finditer(text)]
    spans += [d for d in diff_blocks(text) if not any(s <= d[0] < e for s, e in spans)]
    blank = list(text)
    for s, e in spans:
        blank[s:e] = " " * (e - s)
    spans += _docstrings("".join(blank))
    rest = list(text)
    for s, e in spans:  # blank out fenced blocks so lines inside are not counted twice
        rest[s:e] = " " * (e - s)
    rest = "".join(rest)
    spans += _line_blocks(rest)
    spans += [(m.start(), m.end()) for m in _INLINE.finditer(rest)]
    return [{"start": s, "end": e} for s, e in _merge(spans)]


def code_share(text, spans):
    """Share of the non-space characters that sit inside code spans."""
    total = sum(1 for ch in text if not ch.isspace())
    if not total:
        return 0.0
    inside = sum(1 for sp in spans for ch in text[sp["start"]:sp["end"]] if not ch.isspace())
    return inside / total
