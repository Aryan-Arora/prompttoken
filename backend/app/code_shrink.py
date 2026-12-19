"""Shrink code without changing what it means (checklist C2, first part). No model, no network.

app/code.py keeps code byte-for-byte; this module makes two exceptions, each checked before use:

  JSON           whitespace outside strings is removed. The result must parse to exactly the same
                 value, keys in the same order and duplicates included, or the block is left alone.
                 Number literals are never rewritten. All levels: nothing is lost.
  Stack traces   runs of library frames (site-packages, the standard library, node_modules,
                 node:internal, JDK, Spring and the like) are folded into one line such as
                 "[6 library frames omitted: django]". Kept as written: every frame in your own code,
                 the innermost frame, the library frame your code called into, every error and
                 "Caused by" / "During handling" line, and "... N more" lines. Medium and aggressive.

Everything here returns edits on the original text, [(start, end, replacement, kind)], so callers can
show a diff against what was pasted and keep their protected spans intact.
"""
import json
import re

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


# --- Applying edits ---------------------------------------------------------------------------------

def plan(text, level, code_spans, avoid=()):
    """All edits for `text` at `level`, sorted, skipping any that touch a span in `avoid`
    (the caller's protected spans and locked instructions)."""
    edits = json_edits(text, code_spans)
    if level != "light":
        edits += trace_edits(text)
    keep = []
    for e in sorted(edits):
        if keep and e[0] < keep[-1][1]:
            continue  # overlapping edits: the first wins
        if any(s < e[1] and e[0] < t for s, t in avoid):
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
    frames = 0
    for _, _, new, kind in edits:
        if kind == "frames":
            frames += int(re.search(r"\[(\d+) ", new).group(1))
    return {"json_blocks": sum(1 for e in edits if e[3] == "json"), "frames_omitted": frames}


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
