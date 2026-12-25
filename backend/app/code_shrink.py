"""Shrink code without breaking it (checklist C2). No model, no network.

app/code.py keeps code byte-for-byte; this module makes four exceptions, each checked before use:

  JSON           whitespace outside strings is removed. The result must parse to exactly the same
                 value, keys in the same order and duplicates included, or the block is left alone.
                 Number literals are never rewritten. All levels: nothing is lost.
  Stack traces   runs of library frames (site-packages, the standard library, node_modules,
                 node:internal, JDK, Spring and the like) are folded into one line such as
                 "[6 library frames omitted: django]". Kept as written: every frame in your own code,
                 the innermost frame, the library frame your code called into, every error and
                 "Caused by" / "During handling" line, and "... N more" lines. Medium and aggressive.
  Diffs          unchanged context is cut to DIFF_CONTEXT lines around each change, as
                 `git diff -U1` prints it. Hunk headers are recomputed, so the patch still applies;
                 every added and removed line stays. Medium and aggressive.
  Functions      in a pasted Python, JavaScript or TypeScript file (app/code_js.py), functions that
                 nothing outside the file names, and that no named function uses, keep their
                 signature and lose their body. Aggressive only, and
                 only when the question or traceback names at least one function in the file. This is
                 the one edit that drops code, so callers must show it (summary()["functions"]).

Everything here returns edits on the original text, [(start, end, replacement, kind)], so callers can
show a diff against what was pasted and keep their protected spans intact.
"""
import ast
import json
import re

from . import code, code_js

DIFF_CONTEXT = 1    # unchanged lines kept on each side of a change
MIN_BODY_LINES = 3  # shorten a function only if its body is at least this long
OMITTED = "...  # body omitted"
MIN_FOLD = 2  # fold a run of library frames only if it hides at least this many

# --- JSON -------------------------------------------------------------------------------------------

_FENCE_OPEN = re.compile(r"^[ \t]*(?:`{3,}|~{3,})[^\n]*\n")
_FENCE_CLOSE = re.compile(r"\n[ \t]*(?:`{3,}|~{3,})[ \t]*$")
_JSON_WS = re.compile(r'"(?:[^"\\]|\\.)*"|[ \t\r\n]+', re.S)


def _pairs(items):
    return ["obj", items]  # keep key order and duplicate keys, so the comparison is exact


def _parse(s):
    return json.loads(s, object_pairs_hook=_pairs, parse_float=str, parse_int=str, parse_constant=str)


def minify_json(s):
    """`s` with whitespace outside strings removed, or None if it is not JSON or nothing would change."""
    body = s.strip()
    if not body or body[0] not in "{[":
        return None
    try:
        value = _parse(body)
    except (ValueError, RecursionError):
        return None
    small = _JSON_WS.sub(lambda m: m.group(0) if m.group(0).startswith('"') else "", body)
    if len(small) >= len(body) or _parse(small) != value:
        return None
    return small


def json_edits(text, code_spans):
    """Edits that minify each code span that is a JSON document (fenced or not)."""
    edits = []
    for sp in code_spans:
        start, end = sp["start"], sp["end"]
        chunk = text[start:end]
        head = _FENCE_OPEN.match(chunk)
        if head:
            tail = _FENCE_CLOSE.search(chunk)
            if not tail or tail.start() < head.end():
                continue
            start, end = start + head.end(), start + tail.start()
            chunk = text[start:end]
        lead = len(chunk) - len(chunk.lstrip())
        trail = len(chunk) - len(chunk.rstrip())
        small = minify_json(chunk)
        if small is not None:
            edits.append((start + lead, end - trail, small, "json"))
    return edits


# --- Stack traces -----------------------------------------------------------------------------------

_PY_FRAME = re.compile(r'^(\s*)File "([^"]+)", line \d+(?:, in .*)?$')
_JS_FRAME = re.compile(r"^(\s+)at (?:async )?(?:.*\((.+?)(?::\d+){0,2}\)|(\S+?)(?::\d+){0,2})\s*$")
_JAVA_FRAME = re.compile(r"^(\s+)at ((?:[\w$.]+/)?[\w$.]+)\.[\w$<>]+\([^)]*\)\s*$")

_PY_LIB = re.compile(r"[/\\](?:site|dist)-packages[/\\]|[/\\]lib[/\\]python\d[\d.]*[/\\]|[/\\]Lib[/\\]|^<frozen ")
_JS_LIB = re.compile(r"[/\\]node_modules[/\\]|^node:|^internal[/\\]|^\(?<anonymous>")
_JAVA_LIB = re.compile(r"^(?:[\w.]+/)?(?:java|javax|jdk|sun|com\.sun|jakarta|kotlin|kotlinx|scala|"
                       r"org\.springframework|org\.apache|org\.hibernate|org\.junit|org\.eclipse|io\.netty|"
                       r"reactor|io\.micrometer|com\.fasterxml|org\.glassfish)\.")


def _py_package(path):
    m = re.search(r"[/\\](?:site|dist)-packages[/\\]([^/\\]+)", path)
    if m:
        return m.group(1).removesuffix(".py")
    m = re.search(r"[/\\]([^/\\]+?)(?:\.py)?$", path)
    return m.group(1) if m else "python"


def _js_package(path):
    m = re.search(r"node_modules[/\\]((?:@[^/\\]+[/\\])?[^/\\]+)", path)
    if m:
        return m.group(1).replace("\\", "/")
    return "node" if path.startswith(("node:", "internal")) else "library"


def _java_package(name):
    name = name.split("/")[-1]
    parts = name.split(".")
    return ".".join(parts[:2]) if parts[0] in ("org", "com", "io") else parts[0]


def _frames(lines):
    """Frames as dicts: first and last line index (a Python frame includes its source and ^^^ lines),
    style, whether it is library code, and the package name used in the fold note."""
    out, i = [], 0
    while i < len(lines):
        line = lines[i]
        m = _PY_FRAME.match(line)
        if m:
            indent, path = m.group(1), m.group(2)
            j = i + 1
            while (j < len(lines) and lines[j].strip() and not _PY_FRAME.match(lines[j])
                   and len(lines[j]) - len(lines[j].lstrip()) > len(indent)):
                j += 1
            lib = bool(_PY_LIB.search(path))
            out.append({"first": i, "last": j - 1, "style": "py", "lib": lib, "indent": indent,
                        "pkg": _py_package(path) if lib else ""})
            i = j
            continue
        m = _JAVA_FRAME.match(line)
        if m and "(" in line and not re.search(r"\.(?:js|mjs|cjs|ts|tsx|jsx):\d", line):
            lib = bool(_JAVA_LIB.match(m.group(2)))
            out.append({"first": i, "last": i, "style": "top", "lib": lib, "indent": m.group(1),
                        "pkg": _java_package(m.group(2)) if lib else ""})
            i += 1
            continue
        m = _JS_FRAME.match(line)
        if m:
            path = (m.group(2) or m.group(3) or "").strip()
            lib = bool(_JS_LIB.search(path))
            out.append({"first": i, "last": i, "style": "top", "lib": lib, "indent": m.group(1),
                        "pkg": _js_package(path) if lib else ""})
            i += 1
            continue
        i += 1
    return out


def _runs(frames):
    """Group frames that sit on consecutive lines and share a style: one stack each."""
    runs = []
    for f in frames:
        if runs and runs[-1][-1]["last"] + 1 == f["first"] and runs[-1][-1]["style"] == f["style"]:
            runs[-1].append(f)
        else:
            runs.append([f])
    return runs


def _keep(run):
    """Indexes of frames in one stack that must stay."""
    keep = {k for k, f in enumerate(run) if not f["lib"]}
    if run[0]["style"] == "py":
        keep.add(len(run) - 1)  # innermost frame is printed last
        # the library frame your code called into comes right after one of your frames
        keep.update(k for k in range(1, len(run)) if run[k]["lib"] and not run[k - 1]["lib"])
    else:
        keep.add(0)  # innermost frame is printed first
        keep.update(k for k in range(len(run) - 1) if run[k]["lib"] and not run[k + 1]["lib"])
    return keep


def _note(indent, frames):
    pkgs = []
    for f in frames:
        if f["pkg"] and f["pkg"] not in pkgs:
            pkgs.append(f["pkg"])
    names = ", ".join(pkgs[:3]) + (", ..." if len(pkgs) > 3 else "")
    return f"{indent}[{len(frames)} library frames omitted{': ' + names if names else ''}]"


def trace_edits(text):
    """Edits that fold runs of library frames in every stack trace in `text`."""
    lines = text.split("\n")
    starts, pos = [], 0
    for line in lines:
        starts.append(pos)
        pos += len(line) + 1
    edits = []
    for run in _runs(_frames(lines)):
        keep = _keep(run)
        k = 0
        while k < len(run):
            if k in keep:
                k += 1
                continue
            j = k
            while j < len(run) and j not in keep:
                j += 1
            hidden = run[k:j]
            if len(hidden) >= MIN_FOLD:
                first, last = hidden[0]["first"], hidden[-1]["last"]
                start, end = starts[first], starts[last] + len(lines[last])
                edits.append((start, end, _note(hidden[0]["indent"], hidden), "frames"))
            k = j
    return edits


# --- Diffs ------------------------------------------------------------------------------------------

_HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(.*)$")


def _lines(text):
    """(start offset, line without its newline) for each line of `text`."""
    out, pos = [], 0
    for line in text.split("\n"):
        out.append((pos, line))
        pos += len(line) + 1
    return out


def _hunk_body(lines, i, old, new):
    """Index just past the hunk whose body starts at `i`, or None if its lines do not add up to the
    header's counts (a hand-edited or cut-off diff, which must be left alone)."""
    while old > 0 or new > 0:
        if i >= len(lines):
            return None
        kind = lines[i][1][:1]
        if kind in ("", " "):  # editors strip the space from an empty context line
            old, new = old - 1, new - 1
        elif kind == "-":
            old -= 1
        elif kind == "+":
            new -= 1
        elif kind != "\\":
            return None
        i += 1
    if old or new:
        return None
    while i < len(lines) and lines[i][1].startswith("\\ "):
        i += 1
    return i


def _trim_hunk(lines, head, end):
    """Edits that cut one hunk's context, or [] if there is nothing worth cutting."""
    m = _HUNK.match(lines[head][1])
    old, new = int(m.group(1)), int(m.group(3))
    body = []  # (line index, kind, old line number, new line number)
    for i in range(head + 1, end):
        kind = lines[i][1][:1] or " "
        body.append((i, kind, old, new))
        old += kind in " -"
        new += kind in " +"
    changed = [k for k, row in enumerate(body) if row[1] in "+-"]
    if not changed:
        return []
    keep = set()
    for k in changed:
        keep.add(k)
        for step in (-1, 1):
            left, j = DIFF_CONTEXT, k + step
            while 0 <= j < len(body) and body[j][1] not in "+-" and left:
                keep.add(j)
                left -= body[j][1] == " "
                j += step
    for k, row in enumerate(body):  # a "\ No newline" marker goes with the line above it
        if row[1] == "\\":
            keep.add(k) if k - 1 in keep else keep.discard(k)

    def header(rows, tail=""):
        first = rows[0]
        olds, news = sum(r[1] in " -" for r in rows), sum(r[1] in " +" for r in rows)
        return f"@@ -{first[2]},{olds} +{first[3]},{news} @@{tail}"

    # Groups of kept lines; a short gap costs less than the header that would replace it, so it stays.
    groups = [[min(keep)]]
    for k in sorted(keep)[1:]:
        gap = body[groups[-1][-1] + 1:k]
        if gap and sum(len(lines[row[0]][1]) + 1 for row in gap) > 40:
            groups.append([k])
        else:
            groups[-1] += range(groups[-1][-1] + 1, k + 1)
    if sum(len(g) for g in groups) == len(body):
        return []
    edits, line_end = [], lambda i: lines[i][0] + len(lines[i][1])
    for n, group in enumerate(groups):
        rows = [body[k] for k in group]
        first = rows[0][0]
        if n == 0:
            gone = first - head - 1
            edits.append((lines[head][0], line_end(first - 1), header(rows, m.group(5)), f"diff:{gone}"))
        else:
            before = body[groups[n - 1][-1]][0] + 1
            edits.append((lines[before][0], line_end(first - 1), header(rows), f"diff:{first - before}"))
    last = body[groups[-1][-1]][0]
    if last + 1 < end:
        edits.append((line_end(last), line_end(end - 1), "", f"diff:{end - last - 1}"))
    return edits


def diff_edits(text, code_spans, avoid=()):
    """Edits that trim context in every well-formed hunk inside a code span. A hunk's edits depend on
    each other (the header counts its lines), so it is trimmed whole or, if any edit would touch a
    span in `avoid`, not at all."""
    edits, lines = [], _lines(text)
    i = 0
    while i < len(lines):
        m = _HUNK.match(lines[i][1])
        if not m or not any(s["start"] <= lines[i][0] < s["end"] for s in code_spans):
            i += 1
            continue
        end = _hunk_body(lines, i + 1, int(m.group(2) or 1), int(m.group(4) or 1))
        if end is None:
            i += 1
            continue
        hunk = _trim_hunk(lines, i, end)
        if not any(_touches(e, avoid) for e in hunk):
            edits += hunk
        i = end
    return edits


# --- Functions --------------------------------------------------------------------------------------

_WORD = re.compile(r"[A-Za-z_$][\w$]*")
_TRACEBACK = re.compile(r"^Traceback \(most recent call last\):\n(?:[ \t][^\n]*\n)+[^\s][^\n]*(?:\n|\Z)", re.M)
_DEFS = (ast.FunctionDef, ast.AsyncFunctionDef)


def _python_source(text, start, end):
    """(start, end, tree) of the Python file in a code span, without its fence or a traceback pasted
    directly above or below it, or None."""
    chunk = text[start:end]
    head = _FENCE_OPEN.match(chunk)
    if head:
        tail = _FENCE_CLOSE.search(chunk)
        start, end = start + head.end(), start + tail.start() if tail else end
    pieces = [(start, end)]
    for m in _TRACEBACK.finditer(text, start, end):
        lo, hi = pieces.pop()
        pieces += [(lo, m.start()), (m.end(), hi)]
    for lo, hi in sorted(pieces, key=lambda p: p[0] - p[1]):
        source = text[lo:hi]
        if "\r" in source.replace("\r\n", "") or not source.strip():
            continue
        try:
            return lo, hi, ast.parse(source)
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            continue
    return None


def _functions(tree):
    """[(function node, enclosing class name or None)] for module functions and methods. Functions
    nested in another function belong to it."""
    out = []

    def visit(body, owner):
        for node in body:
            if isinstance(node, _DEFS):
                out.append((node, owner))
            elif isinstance(node, ast.ClassDef):
                visit(node.body, node.name)
            else:  # definitions under a module-level if/try/with
                for field in ("body", "orelse", "finalbody"):
                    visit(getattr(node, field, None) or [], owner)
                for handler in getattr(node, "handlers", None) or []:
                    visit(handler.body, owner)

    visit(tree.body, None)
    return out


def _uses(node):
    """Every name and attribute a function mentions: calls, properties, callbacks, decorators."""
    names = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Name):
            names.add(n.id)
        elif isinstance(n, ast.Attribute):
            names.add(n.attr)
    return names


def _needed(functions, named):
    """Indexes of functions to keep whole: the named ones and, repeatedly, whatever they use.
    `functions` is [(name, enclosing class name or None, names it mentions)]."""
    keep = {k for k, (name, owner, _) in enumerate(functions) if name in named or owner in named}
    by_name, setup = {}, {}  # setup: class name -> its set-up methods
    for k, (name, owner, _) in enumerate(functions):
        by_name.setdefault(name, []).append(k)
        if owner and name in ("__init__", "__post_init__", "__new__", "constructor"):
            setup.setdefault(owner, []).append(k)
    todo = list(keep)
    while todo:
        _, owner, used = functions[todo.pop()]
        # Building an object, or running a method on one, runs its set-up code.
        reached = [k for name in used for k in by_name.get(name, [])]
        reached += [k for name in used | {owner} for k in setup.get(name, [])]
        for k in reached:
            if k not in keep:
                keep.add(k)
                todo.append(k)
    return keep


def slice_edits(text, code_spans, hint=""):
    """Edits that shorten functions the prompt does not ask about in pasted Python, JavaScript and
    TypeScript files."""
    edits = []
    for span in code_spans:
        found = _python_source(text, span["start"], span["end"])
        if not found:
            edits += _js_slices(text, span["start"], span["end"], hint)
            continue
        start, end, tree = found
        functions = _functions(tree)
        named = set(_WORD.findall(text[:start] + "\n" + text[end:] + "\n" + hint))
        keep = _needed([(f.name, owner, _uses(f)) for f, owner in functions], named)
        if not keep:
            continue  # nothing says which function matters, so nothing is cut
        source = text[start:end]
        lines = _lines(source)

        def at(line, col):  # ast columns are UTF-8 byte offsets
            offset, body = lines[line - 1]
            return offset + len(body.encode("utf-8")[:col].decode("utf-8"))

        here = []
        for k, (f, _) in enumerate(functions):
            first, last = f.body[0], f.body[-1]
            top = min([first.lineno] + [d.lineno for d in getattr(first, "decorator_list", [])])
            offset, line = lines[top - 1]
            begins = offset + len(line) - len(line.lstrip())
            shares_line = top == first.lineno and at(top, first.col_offset) != begins  # "...): return x"
            if k in keep or shares_line or last.end_lineno - top + 1 < MIN_BODY_LINES:
                continue
            here.append((begins, at(last.end_lineno, last.end_col_offset),
                         OMITTED, f"slice:{f.name}"))
        try:
            ast.parse(apply(source, here))
        except (SyntaxError, ValueError):
            continue
        edits += [(s + start, e + start, new, kind) for s, e, new, kind in here]
    return edits


def is_source(text):
    """Whether the text is one complete Python, JavaScript or TypeScript file, with no fence around it
    (JavaScript reads the backticks of two fenced blocks as strings)."""
    if re.search(r"^[ \t]*(?:`{3,}|~{3,})", text, re.M):
        return False
    try:
        ast.parse(text)
        return True
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return code_js.parse(text) is not None


def _js_slices(text, start, end, hint):
    """slice_edits for one code span that is not Python."""
    head = _FENCE_OPEN.match(text[start:end])
    if head:
        if not code_js.FENCE.match(head.group(0)):
            return []  # fenced as some other language
        tail = _FENCE_CLOSE.search(text[start:end])
        start, end = start + head.end(), start + tail.start() if tail else end
    pieces = [(start, end)]  # without an error's stack pasted above or below the file
    for m in code_js.STACK.finditer(text, start, end):
        lo, hi = pieces.pop()
        pieces += [(lo, m.start()), (m.end(), hi)]
    start, end = max(pieces, key=lambda p: p[1] - p[0])
    source = text[start:end]
    functions = code_js.functions(source)
    if not functions:
        return []
    named = set(_WORD.findall(text[:start] + "\n" + text[end:] + "\n" + hint))
    keep = _needed([(f.name, f.owner, f.uses) for f in functions], named)
    if not keep:
        return []
    here = [(f.start, f.end, code_js.OMITTED, f"slice:{f.name}") for k, f in enumerate(functions)
            if k not in keep and f.lines >= MIN_BODY_LINES]
    if not here or code_js.parse(apply(source, here)) is None:
        return []
    return [(s + start, e + start, new, kind) for s, e, new, kind in here]


# --- Applying edits ---------------------------------------------------------------------------------

def _touches(edit, avoid):
    return any(s < edit[1] and edit[0] < t for s, t in avoid)


def plan(text, level, code_spans, avoid=(), hint=""):
    """All edits for `text` at `level`, sorted, skipping any that touch a span in `avoid`
    (the caller's protected spans and locked instructions). `hint` is a question asked outside the
    text; the functions it names are kept whole."""
    edits = json_edits(text, code_spans)
    if level != "light":
        diffs = code.diff_blocks(text)  # folding a trace inside a patch would break its line counts
        edits += [e for e in trace_edits(text) if not _touches(e, diffs)]
        edits += diff_edits(text, code_spans, avoid)
    if level == "aggressive":
        edits += slice_edits(text, code_spans, hint)
    keep = []
    for e in sorted(edits):
        if keep and e[0] < keep[-1][1]:
            continue  # overlapping edits: the first wins
        if _touches(e, avoid):
            continue
        keep.append(e)
    return keep


def apply(text, edits):
    out, pos = [], 0
    for start, end, new, _ in edits:
        out.append(text[pos:start])
        out.append(new)
        pos = end
    out.append(text[pos:])
    return "".join(out)


def _moved(pos, edits):
    """Where a position outside every edit lands after the edits."""
    return pos + sum(len(new) - (end - start) for start, end, new, _ in edits if end <= pos)


def map_span(start, end, edits):
    """A span of the original text in the edited text; a span edge inside an edit moves to that
    edit's edge, so the span still covers the replacement."""
    for s, e, new, _ in edits:
        if s < start < e:
            start = s
        if s < end < e:
            end = e
    return _moved(start, edits), _moved(end, edits)


def summary(edits):
    """What the edits did, for the reason line and the interface."""
    frames = context = 0
    functions = []
    for _, _, new, kind in edits:
        kind, _, detail = kind.partition(":")
        if kind == "frames":
            frames += int(re.search(r"\[(\d+) ", new).group(1))
        elif kind == "diff":
            context += int(detail)
        elif kind == "slice":
            functions.append(detail)
    return {"json_blocks": sum(1 for e in edits if e[3] == "json"), "frames_omitted": frames,
            "diff_lines_omitted": context, "functions_shortened": len(functions), "functions": functions}


def mark_segments(segments, edits):
    """Flag removed and added diff segments that fall inside these edits, so the risky-word scan,
    which is for prose, skips them (a folded frame's line numbers are not lost facts)."""
    pos = 0
    for seg in segments:
        size = 0 if seg["kind"] == "added" else len(seg["text"])
        if seg["kind"] != "kept" and any(s <= pos and pos + size <= e for s, e, _, _ in edits):
            seg["code_shrink"] = True
        pos += size
    return segments
