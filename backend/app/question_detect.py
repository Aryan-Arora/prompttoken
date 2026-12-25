"""Find a question that the user typed inside the prompt itself.

Compression that keeps only what a question needs (RAG, long-context QA) used to work only when the
question was typed into a separate box. People paste "document ... question" as one block, so this
looks for the question inside it.

Rules, deliberately narrow because a wrong guess drops text:
* The text must be long enough to have something to cut (MIN_CHARACTERS).
* A labelled line ("Question: ...", "Q: ...") counts anywhere; the last one wins.
* Otherwise a sentence ending in "?" counts only in the last 15% of the text (the usual place for the
  question after the context) or, failing that, the first 15% (question first, then the context).
  Question marks in the middle are ignored: they are usually part of the document.
* A question is 3 to 60 words and under 300 characters.
* A last paragraph of one line that starts like a question ("what is the allowance", "tell me how long
  I have") counts without the "?", because many people leave it out. A line ending in a full stop
  counts only after "tell me" and the like: documents do end with "When in doubt, ask HR."
* In a log, only the first and last few lines are looked at, and never a line that is itself a log line.
This is a heuristic, not understanding; tests/test_question_detect.py pins its behaviour.
"""
import re

MIN_CHARACTERS = 400
EDGE = 0.15
MAX_QUESTION_CHARACTERS = 300

_LABELLED = re.compile(r"^[ \t]*(?:question|query|q)\s*[:.)\-]\s*(?P<q>\S[^\n]*)$", re.I | re.M)
_ASKING = re.compile(r"[^.!?\n]*[^.!?\n\s][^.!?\n]*\?", re.M)

_ASK = r"(?:tell me|show me|explain|find out|can you (?:tell me|explain))\s+"
_WH = r"(?:what|which|who|whom|whose|when|where|why|how)\b"
_UNMARKED = re.compile(rf"^(?:{_ASK}(?:{_WH}|if\b|whether\b).*|(?!how to\b){_WH}[^.:;,!]*)$", re.I)
LOG_EDGE_LINES = 3


def _acceptable(text):
    words = len(text.split())
    return 3 <= words <= 60 and len(text) <= MAX_QUESTION_CHARACTERS


def find_question(text):
    """Return {"text", "start", "end"} for the question inside `text`, or None."""
    if len(text) < MIN_CHARACTERS:
        return None

    labelled = [m for m in _LABELLED.finditer(text) if _acceptable(m.group("q"))]
    if labelled:
        m = labelled[-1]
        return {"text": m.group("q").strip(), "start": m.start(), "end": m.end()}

    n = len(text)
    asked = []
    for m in _ASKING.finditer(text):
        body = m.group().strip()
        if not _acceptable(body):
            continue
        start = m.start() + (len(m.group()) - len(m.group().lstrip()))
        asked.append({"text": body, "start": start, "end": m.end()})
    tail = [q for q in asked if q["start"] >= (1 - EDGE) * n]
    if tail:
        return tail[-1]
    body = text.rstrip()
    start = body.rfind("\n\n") + 2
    last = body[start:].strip()
    if start > 1 and "\n" not in last and len(last.split()) >= 4 and _acceptable(last) and _UNMARKED.match(last):
        start = body.rindex(last)
        return {"text": last, "start": start, "end": start + len(last)}
    head = [q for q in asked if q["end"] <= EDGE * n]
    return head[0] if head else None


def find_log_question(text, is_log_line):
    """The question typed above or below a pasted log, or None. `is_log_line` tells the log's own lines
    apart, because URLs and messages in a log contain question marks too."""
    rows, at = [], 0
    for line in text.split("\n"):
        if line.strip():
            rows.append((at, line))
        at += len(line) + 1
    for start, line in rows[::-1][:LOG_EDGE_LINES] + rows[:LOG_EDGE_LINES]:
        if is_log_line(line):
            continue
        labelled = _LABELLED.match(line)
        asked = labelled.group("q").strip() if labelled else None
        if not asked:
            marked = [m.group().strip() for m in _ASKING.finditer(line) if line[m.end():m.end() + 1] in ("", " ")]
            asked = marked[-1] if marked else line.strip() if _UNMARKED.match(line.strip()) else None
        if asked and _acceptable(asked) and asked[0].isalpha():
            begin = start + line.index(asked)
            return {"text": asked, "start": begin, "end": begin + len(asked)}
    return None
