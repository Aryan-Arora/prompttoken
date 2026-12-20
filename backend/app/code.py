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

_FENCE = re.compile(r"^[ \t]*(`{3,}|~{3,}(?=[A-Za-z]))[^\n]*\n.*?(?:^[ \t]*\1|\Z)", re.S | re.M)
_INLINE = re.compile(r"(?<!`)`[^`\n]+`(?!`)")

_CODE_PATTERNS = [
    r"^\s*(?:async\s+)?def\s+\w+\s*\(.*$",
    r"^\s*class\s+\w+.*[:{]\s*$",
    r"^\s*(?:import\s+[\w.]+|from\s+[\w.]+\s+import\s)",
    r"^\s*import\s+(?:[{*\"']|\w+\s*,|\w+\s+from\s)",
    r"^\s*(?:if|elif|while|for|with|try|except|else|finally|match|case)\b[^.!?]*:\s*(?:#.*)?$",
    r"^\s*(?:if|for|while|switch|catch)\s*\(",
    r"^\s*}?\s*else\b",
    r"^\s*(?:return|raise|yield|await|throw|break|continue|pass)\b[^.!?]*$",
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
    # diffs
    r"^(?:diff --git |index [0-9a-f]+\.\.|--- |\+\+\+ |@@ )",
]
_CODE_LINE = re.compile("|".join(_CODE_PATTERNS))
_STRONG = re.compile("|".join([
    r"^Traceback \(most recent call last\):",
    r"^\s+File \".*\", line \d+",
    r"^[\w.]*(?:Error|Exception|Warning)(?::|$)",
    r"^(?:diff --git |index [0-9a-f]+\.\.|--- |\+\+\+ |@@ )",
]))
_TRIPLE = re.compile(r"(\"\"\"|''')[\s\S]*?(?:\1|\Z)")
_SENTENCE = re.compile(r"^\s*[A-Z][^{};=<>]*[.!?]\s*$")
_DIFF_LINE = re.compile(r"^[+-](?![+-]{2}\s)")


def _is_code(line, in_block=False):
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
            end = starts[last] + len(lines[last])
            spans.append((starts[i], end))
        i = last + 1
    return spans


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
