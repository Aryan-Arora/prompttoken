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
This is a heuristic, not understanding; tests/test_question_detect.py pins its behaviour.
"""
import re

MIN_CHARACTERS = 400
EDGE = 0.15
MAX_QUESTION_CHARACTERS = 300

_LABELLED = re.compile(r"^[ \t]*(?:question|query|q)\s*[:.)\-]\s*(?P<q>\S[^\n]*)$", re.I | re.M)
_ASKING = re.compile(r"[^.!?\n]*[^.!?\n\s][^.!?\n]*\?", re.M)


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
    head = [q for q in asked if q["end"] <= EDGE * n]
    return head[0] if head else None
