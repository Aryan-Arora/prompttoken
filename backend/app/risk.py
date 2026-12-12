"""Meaning-risk check: which risky tokens did compression remove that appear
nowhere in the compressed text?

A token is only reported as lost if it is absent from the output entirely, so
removing one of two duplicate "never reveal" sentences is not flagged, but
dropping the only "never" or the only "8842091" is.
"""
import re

_WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9_\-./']*")
_PHRASES = [re.compile(p, re.I) for p in (r"\bat most\b", r"\bat least\b")]

NEGATIONS = {"not", "no", "never", "cannot", "without", "none", "nor", "neither"}
CONSTRAINTS = {
    "must", "shall", "always", "only", "exactly", "required", "mandatory",
    "forbidden", "prohibited", "except", "unless", "maximum", "minimum",
}


def _classify(word, sentence_start):
    low = word.lower().rstrip(".'")
    if low in NEGATIONS or low.endswith("n't"):
        return "negation"
    if low in CONSTRAINTS:
        return "constraint"
    if any(c.isdigit() for c in word):
        return "number or id"
    if word.isupper() and len(word) >= 2:
        return "name or acronym"
    if word[0].isupper() and not sentence_start:
        return "name"
    return None


def risky_tokens(text):
    """Return {token: reason} for risky tokens in text."""
    found = {}
    for m in _WORD.finditer(text):
        before = text[: m.start()].rstrip()
        sentence_start = not before or before[-1] in ".!?:\n"
        reason = _classify(m.group(), sentence_start)
        if reason:
            found.setdefault(m.group().rstrip(".'"), reason)
    for pat in _PHRASES:
        for m in pat.finditer(text):
            found.setdefault(m.group().lower(), "constraint")
    return found


def _present(token, text):
    pattern = r"(?<![A-Za-z0-9])" + re.escape(token) + r"(?![A-Za-z0-9])"
    return re.search(pattern, text, re.I) is not None


def find_lost(compressed, segments):
    """Mark removed segments that contain lost risky tokens; return the unique lost items."""
    lost_all = {}
    for seg in segments:
        if seg["kind"] != "removed":
            continue
        lost = [
            {"token": tok, "reason": reason}
            for tok, reason in risky_tokens(seg["text"]).items()
            if not _present(tok, compressed)
        ]
        if lost:
            seg["risky"] = True
            seg["lost"] = lost
            for item in lost:
                lost_all.setdefault((item["token"].lower(), item["reason"]), item)
    return list(lost_all.values())


# --- Possible meaning changes ---------------------------------------------------------------------
# Heuristics, not understanding. They look for the two ways pruning most often changes meaning
# without dropping a "risky" token: removing who does something ("I want you to focus" -> "I want to
# focus"), and keeping a sentence that points back at one that was dropped ("It costs $5" after the
# sentence naming "it" is gone).

OBJECTS = {"you", "him", "her", "them", "us", "me"}
CAUSATIVES = {"let", "make", "help", "have", "want", "ask", "tell", "need", "expect", "allow"}
REFERENCES = {"this", "that", "these", "those", "it", "they", "he", "she", "its", "their", "his",
              "her", "however", "therefore", "thus", "so", "but", "also", "then", "otherwise",
              "instead", "such", "both"}
_FIRST_WORD = re.compile(r"[A-Za-z']+")
MAX_EXAMPLES = 5


def meaning_changes(original, compressed, segments):
    """Return [{kind, text}] for places where the meaning may have changed, at most MAX_EXAMPLES."""
    from . import compressor  # local import: compressor imports nothing from here, keep it that way

    found = []
    # 1. The person asked to act was removed: "I want you to focus" -> "I want to focus",
    #    "ask them to vote" -> "ask to vote", "let us decide" -> "let decide". Possessives ("your
    #    response") and "Can you write" are left alone: removing them rarely changes who acts.
    for i, seg in enumerate(segments):
        if seg["kind"] != "removed":
            continue
        words = re.findall(r"[A-Za-z']+", seg["text"])
        if not words or len(words) > 4:
            continue
        before = segments[i - 1]["text"] if i else ""
        after = segments[i + 1]["text"] if i + 1 < len(segments) else ""
        stream = [w.lower() for w in re.findall(r"[A-Za-z']+", seg["text"] + " " + after)][:len(words) + 2]
        prev = (re.findall(r"[A-Za-z']+", before)[-1:] or [""])[0].lower()
        for j, w in enumerate(stream[:len(words)]):
            nxt = stream[j + 1] if j + 1 < len(stream) else ""
            if w in OBJECTS and (nxt == "to" or (j == 0 and prev in CAUSATIVES)):
                found.append({"kind": "who_or_what_removed",
                              "text": f"…{before[-30:].strip()} [{seg['text'].strip()}] {after[:30].strip()}…".replace("\n", " ")})
                break
    # 2. A kept sentence that opens with "It", "This", "However"... while every sentence before it in
    #    its paragraph was dropped, so whatever it points back to is gone.
    paragraph_kept, dropped_before = False, False
    for _, _, raw in compressor.sentence_units(original):
        unit = raw.strip()
        if unit:
            kept = unit in compressed
            m = _FIRST_WORD.match(unit)
            if (kept and not paragraph_kept and dropped_before and m
                    and m.group().lower() in REFERENCES):
                found.append({"kind": "reference_without_context", "text": unit[:120]})
            paragraph_kept = paragraph_kept or kept
            dropped_before = dropped_before or not kept
        if "\n\n" in raw or (raw.endswith("\n") and not unit):
            paragraph_kept, dropped_before = False, False
    unique = []
    for item in found:
        if item not in unique:
            unique.append(item)
    return unique[:MAX_EXAMPLES]
