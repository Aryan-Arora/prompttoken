"""Layer 1: rule-based compressor.

Pipeline: split text into protected / unprotected pieces -> split unprotected
pieces into sentence units -> strip filler -> drop near-duplicate sentences ->
normalize whitespace. Protected text is copied through byte-for-byte.
"""
import re
from difflib import Match, SequenceMatcher

from . import writing

# (pattern, replacement). Order matters: longer phrases first.
FILLER_RULES = [
    # "I was wondering if you could (please) help" -> "Help": dropping only "if you could please" left
    # "I was wondering help", so the whole lead-in goes together.
    (r"\b(?:I was|I'm|I am|I was just|I'm just|I am just) wondering (?:if|whether) you (?:could|can|would|might)"
     r"(?: possibly)?(?: please)?,?\s*", ""),
    (r"\bif you would be so kind,?\s*", ""),
    (r"\bif you (?:could|can) please,?\s*", ""),
    (r"\b(?:I would like you to|I want you to|I need you to)\s+", ""),
    (r"\bplease,?\s*", ""),
    (r"\bkindly\s+", ""),
    (r"\bfeel free to\s+", ""),
    (r"\bbasically,?\s*", ""),
    (r"\b(?:thanks|thank you) in advance[.!]?\s*", ""),
    (r"\bI hope this (?:message )?finds you well[.,!]?\s*", ""),
    (r"\bin order to\b", "to"),
    (r"\bdue to the fact that\b", "because"),
    (r"\bat this point in time\b", "now"),
    (r"\bin the event that\b", "if"),
    (r"\bwith regard to\b", "about"),
]
_FILLER = [(re.compile(p, re.IGNORECASE), r) for p, r in FILLER_RULES]

# Whole sentences that are only a greeting, a thank-you or a request for help. They are dropped as a
# unit; removing "please" from "Please and thank you." alone left "And thank you." (simulation,
# 2026-12-14). English only, and only when the sentence is nothing but the pleasantry.
_PLEASANTRY_SENTENCE = re.compile(
    r"^\s*(?:"
    r"please and thank you|thank you(?: (?:so|very) much)?(?: in advance)?(?: for (?:your|the) help)?"
    r"|thanks(?: (?:so|very) much| a lot| a ton| again)?(?: in advance)?(?:,? you(?:'re| are) (?:the best|awesome|a star))?"
    r"|many thanks|cheers|much appreciated|(?:I )?(?:really )?appreciate (?:it|your help|the help)(?: with this)?"
    r"|I (?:really |would really |would )?appreciate (?:it|your help|the help)(?: with this)?"
    r"|(?:hi|hey|hello|good (?:morning|afternoon|evening))(?: there| everyone| all)?(?: [A-Z][\w-]*)?"
    r"|(?:so,? )?I (?:need|could use|would like) (?:some|your) help(?: with (?:something|this))?"
    r"|(?:I was|I'm|I am)(?: just)? wondering (?:if|whether) you (?:could|can|would)(?: please)? help me"
    r"(?: with (?:something|this))?|can you help me(?: with (?:something|this))?\??"
    r")\s*(?:[.!]+\s*)?$",
    re.I,
)
# The same closers glued to the end of a sentence that did not end cleanly ("...like:\n* opq Thanks a
# lot!", "...``` I really appreciate your help with this."). Case-sensitive on the first word, so
# reported speech such as "He said thank you." is left alone.
_PLEASANTRY_SUFFIX = re.compile(
    r"(?<=\S)[ \t]+(?:Please and thank you|Thank you(?: (?:so|very) much)?(?: in advance)?|"
    r"Thanks(?: (?:so|very) much| a lot| a ton| again)?(?: in advance)?(?:,? you(?:'re| are) (?:the best|awesome|a star))?|"
    r"Many thanks|Cheers|Much appreciated|I (?:really |would really )?appreciate (?:it|your help|the help)(?: with this)?)"
    r"[ \t]*(?![ \t])[.!]*(\s*)$"
)
# A greeting in front of the request: "Hi Claude, write..." -> "Write...".
_GREETING_PREFIX = re.compile(
    r"^(\s*)(?:hi|hey|hello|good (?:morning|afternoon|evening))(?: there| everyone| all)?"
    r"(?: (?:Claude|ChatGPT|GPT|Gemini|Copilot|team|guys|folks))?\s*[,!]\s+(?=\w)",
    re.I,
)
_SOFTENERS = [
    (re.compile(r"\bif it'?s not too much trouble,?\s*", re.I), ""),
    (re.compile(r"\bI would (?:really )?appreciate it if you (?:could|would)\s+", re.I), ""),
]

# Politeness words in other languages: the same kind of words as English "please" and "thanks in
# advance", which passed the English tests. Applied only to text detected as that language
# (app/language.py), and case-sensitive where a word is also a noun (German "die Bitte").
_BEFORE = r"(?:,\s*|(?<!\s)\s+|)"  # the comma and space in front; one try for each run of spaces
LANGUAGE_FILLER_RULES = {
    "es": [(_BEFORE + r"\bpor favor\b,?\s*", " ", re.I), (r"^\s*(?:gracias de antemano|muchas gracias de antemano)[.!]?\s*$", "", re.I)],
    "pt": [(_BEFORE + r"\bpor favor\b,?\s*", " ", re.I), (r"^\s*(?:desde já,? )?obrigad[oa] desde já[.!]?\s*$", "", re.I)],
    "fr": [(_BEFORE + r"\bs'il (?:vous|te) pla[iî]t\b,?\s*", " ", re.I), (r"^\s*merci d'avance[.!]?\s*$", "", re.I)],
    "it": [(_BEFORE + r"\bper (?:favore|piacere|cortesia)\b,?\s*", " ", re.I), (r"^\s*grazie in anticipo[.!]?\s*$", "", re.I)],
    "de": [(r"(?<=[\s,])bitte\b,?\s*", "", 0), (r"^(\s*)Bitte,?\s+", r"\1", 0),
           (r"^\s*(?:vielen )?danke? im voraus[.!]?\s*$", "", re.I)],
    "hi": [(r"(?:^|(?<=\s))कृपया,?\s*", "", 0), (r"(?:^|(?<!\s)\s+)अग्रिम धन्यवाद[।.!]?\s*$", "", 0)],
}
_LANGUAGE_FILLER = {lang: [(re.compile(p, flags), r) for p, r, flags in rules]
                    for lang, rules in LANGUAGE_FILLER_RULES.items()}

NEGATIONS = {"not", "no", "never", "cannot", "without", "none", "nor"}
DUP_CONTAINMENT = 0.8
DUP_MIN_WORDS = 4

# Full stops of other scripts end a sentence without a space after them: Hindi and other Indian
# languages (danda), Chinese and Japanese, Urdu and Arabic. A stop inside closing quotes does not,
# because the sentence often goes on ("..." he said).
_STOPS = "\u0964\u0965\u3002\uff61\uff01\uff1f\u06d4\u061f"
_CLOSERS = "\u300d\u300f\u201d\u2019\uff09)\u3011\u300b\"'"
# The lookbehinds change no match: they stop a long run of full stops being tried again from every one.
_SENTENCE = re.compile(rf".*?(?:(?<![.!?])[.!?]+(?:\s+|$)|(?<![{_STOPS}])[{_STOPS}]+(?![{_CLOSERS}{_STOPS}.!?])\s*|\n+|$)", re.S)
# A full stop after one of these is not the end of a sentence ("Dr. Smith", "e.g. logs", "J. Doe").
_ABBREVIATIONS = {
    "dr", "mr", "mrs", "ms", "prof", "st", "sr", "jr", "vs", "etc", "e.g", "i.e", "eg", "ie", "no",
    "fig", "inc", "ltd", "co", "approx", "dept", "est", "u.s", "u.k", "mt", "cf", "al", "jan", "feb",
    "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec", "op", "vol", "p", "pp",
}


def _ends_mid_sentence(piece, line_start):
    """True if piece ends with a full stop that does not end a sentence."""
    stripped = piece.rstrip()
    if not stripped.endswith(".") or "\n" in piece[len(stripped):]:
        return False
    body = stripped[:-1]
    if not body or body[-1].isspace():
        return False
    raw = body.rsplit(None, 1)[-1]
    word = raw.lstrip("([\"'").lower()
    if word in _ABBREVIATIONS or (len(word) == 1 and word.isalpha()):
        return True
    # "1. " starting a line is a list number, not a sentence of its own
    return line_start and word.isdigit() and piece.strip() == raw + "."


def sentence_units(text):
    """(start, end, text) for each sentence, keeping abbreviations and list numbers with the
    sentence they belong to. Units cover the text exactly, in order."""
    bounds = []
    last = ""  # the newest part of the newest unit, which holds its last word
    for m in _SENTENCE.finditer(text):
        if not m.group():
            continue
        if bounds:
            start, end = bounds[-1]
            whole = end - start == len(last)
            line_start = whole and (start == 0 or text[start - 1] == "\n")
            if _ends_mid_sentence(last, line_start):
                bounds[-1] = (start, m.end())
                last = m.group()
                continue
        bounds.append(m.span())
        last = m.group()
    return [(start, end, text[start:end]) for start, end in bounds]


def _gap(piece):
    return piece[len(piece.rstrip()):]


def join_kept(units, keep):
    """Join the kept units. When dropped sentences held a paragraph or line break, the break moves to
    the kept sentence before them, so two paragraphs are never fused into one line."""
    out = []
    pending = ""
    for unit, kept in zip(units, keep):
        piece = unit[2]
        gap = _gap(piece)
        if kept:
            if out and pending.count("\n") > _gap(out[-1]).count("\n"):
                out[-1] = out[-1][: len(out[-1]) - len(_gap(out[-1]))] + pending
            out.append(piece)
            pending = ""
        elif gap.count("\n") > pending.count("\n"):
            pending = gap
    return "".join(out)
# Word characters, plus the combining marks and joiners that \w misses (Hindi vowel signs and the like),
# so a word in an Indic script is not cut into pieces in the comparison view.
_WORDCHAR = r"[\w\u0300-\u036f\u0483-\u0489\u0591-\u05c7\u064b-\u065f\u0670\u0900-\u0dff\u0e00-\u0e7f\u200c\u200d]"
_DIFF_TOKEN = re.compile(rf"\s+|{_WORDCHAR}+|[^\w\s]")


def _merge_spans(spans, n):
    clean = sorted((max(0, s), min(n, e)) for s, e in spans if min(n, e) > max(0, s))
    merged = []
    for s, e in clean:
        if merged and s <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))
    return merged


def _is_negation(word):
    return word in NEGATIONS or word.endswith("n't")


# Include the first name, initials, non-ASCII words, signs and decimal parts.
# A reminder prefix is optional in otherwise identical instructions.
_REMINDER = re.compile(r"^\s*remember:\s*", re.I)
_FACT_WORD = re.compile(r"[+−-]?\d+(?:[.,]\d+)*%?|[\w'’]+")


def _signature(sentence):
    words = _FACT_WORD.findall(_REMINDER.sub("", sentence))
    facts = []
    for index, word in enumerate(words):
        normalized = word.lower().replace("’", "'")
        if _is_negation(normalized):
            facts.append((index, normalized))
        elif not word.isascii() or any(c.isdigit() or c.isupper() for c in word):
            facts.append((index, word))
    return {
        "set": {word.lower() for word in words},
        "facts": facts,
        "n": len(words),
        # Keep the script-aware comparison too. It includes combining marks missed by the word regex.
        "other": writing.other_words(sentence),
        "error": bool(_ERROR_MARK.search(_ANSI_CODE.sub(" ", sentence))),
    }


_ANSI_CODE = re.compile(r"(?:\x1b|\^\[)\[[0-9;?]*[ -/]*[@-~]")  # terminal colours glue to words and hide \b
_ERROR_MARK = re.compile(r"\b(?:error|errors|fail|failed|failure|exception|traceback|fatal|panic)\b", re.I)


def _near_duplicate(a, b):
    if a["n"] < DUP_MIN_WORDS or b["n"] < DUP_MIN_WORDS:
        return False
    # A repeated error line is evidence (how often, and where); never merge it away.
    if a["error"] or b["error"]:
        return False
    # Never merge sentences that differ in negation, numbers, or names: that is
    # how compression silently flips or loses meaning.
    if a["facts"] != b["facts"] or a["other"] != b["other"]:
        return False
    overlap = len(a["set"] & b["set"]) / min(len(a["set"]), len(b["set"]))
    return overlap >= DUP_CONTAINMENT


# Word comparisons one text may spend on near-duplicates; sentences past it are kept as they are.
_DUP_WORK = 20_000_000


class SeenSentences:
    """The sentences kept so far. Only those with the same facts can be near-duplicates, so a new one is
    compared with those alone."""

    def __init__(self):
        self.groups, self.left = {}, _DUP_WORK

    @staticmethod
    def _key(sig):
        return tuple(sig["facts"]), sig["other"]

    def add(self, name, sig):
        if sig["n"] >= DUP_MIN_WORDS and not sig["error"]:
            self.groups.setdefault(self._key(sig), {})[name] = sig

    def remove(self, name, sig):
        del self.groups[self._key(sig)][name]

    def near_duplicates(self, sig):
        """Names of the near-duplicates, oldest first. Remove one only after the loop is over."""
        group = self.groups.get(self._key(sig), {})
        for name, other in group.items():
            self.left -= min(len(sig["set"]), len(other["set"])) + 8
            if self.left < 0:
                return
            if _near_duplicate(other, sig):
                yield name


def _strip_filler(sentence, language="en"):
    if language == "en" and _PLEASANTRY_SENTENCE.match(sentence):
        return _whitespace_only(sentence.rstrip(" \t"))
    out = sentence
    english = [(_GREETING_PREFIX, r"\1"), (_PLEASANTRY_SUFFIX, r"\1")] + _SOFTENERS if language == "en" else []
    for pattern, repl in english + _FILLER + _LANGUAGE_FILLER.get(language, []):
        out = pattern.sub(repl, out)
    if out == sentence:
        return sentence
    out = re.sub(r"[ \t]{2,}", " ", out)
    # French puts a space before ? ! : ; so only commas and full stops are pulled in there.
    out = re.sub(r"(?<!\s)\s+([,.])" if language == "fr" else r"(?<!\s)\s+([,.;:!?])", r"\1", out)
    out = re.sub(r"^(\s*)[,;:]\s*", r"\1", out)
    out = re.sub(r"([¿¡])\s+", r"\1", out)
    orig_first = re.search(r"[^\W\d_]", sentence)
    new_first = re.search(r"[^\W\d_]", out)
    if orig_first and new_first and orig_first.group().isupper() and new_first.group().islower():
        i = new_first.start()
        out = out[:i] + out[i].upper() + out[i + 1 :]
    # nothing left but stray punctuation; markup such as ``` or *** is kept
    if re.fullmatch(r"[\s,.;:!?¿¡-]*", out):
        return _whitespace_only(out)
    return out


def _normalize_whitespace(run):
    run = re.sub(r"(?<![ \t])[ \t]+\n", "\n", run)
    run = re.sub(r"\n{3,}", "\n\n", run)
    run = re.sub(r"(?<=\S)[ \t]{2,}", " ", run)
    return run


# Word diffs grow quadratically, so long texts are first aligned sentence by sentence.
_LONG_DIFF_TOKENS = 4000
_WINDOW = 1200
# Comparison work one preview may do, in pairs of tokens. Past this (very long or very repetitive text) it
# only lines up the matching start and end of each stretch.
_DIFF_PAIRS = 600_000_000


class _Matcher(SequenceMatcher):
    """difflib's own alignment with a faster search for the longest match. Every distinct token becomes
    one character, so Python's substring search does the work that difflib does item by item. The search
    stops once `budget` (a one-item list shared by the diffs of one preview) is used up; the result still
    rebuilds both texts."""

    def __init__(self, a, b, budget):
        super().__init__(None, a, b, autojunk=False)
        self._budget = budget
        codes = {}
        self._a, self._b = ("".join([chr(codes.setdefault(t, len(codes))) for t in side]) for side in (a, b))

    def find_longest_match(self, alo=0, ahi=None, blo=0, bhi=None):
        ahi = len(self._a) if ahi is None else ahi
        bhi = len(self._b) if bhi is None else bhi
        a, b = self._a, self._b[blo:bhi]
        cost = (ahi - alo) * (bhi - blo)
        if cost > self._budget[0]:
            return self._ends(alo, ahi, blo, bhi)
        self._budget[0] -= cost
        start = size = 0
        for i in range(alo, ahi):
            if i + size >= ahi:
                break
            while i + size < ahi and a[i:i + size + 1] in b:  # only a longer match replaces the first one
                size += 1
                start = i
        if not size:
            return Match(alo, blo, 0)
        return Match(start, blo + b.find(a[start:start + size]), size)

    def _ends(self, alo, ahi, blo, bhi):
        a, b, most = self._a, self._b, min(ahi - alo, bhi - blo)
        size = next((n for n in range(most) if a[alo + n] != b[blo + n]), most)
        if size:
            return Match(alo, blo, size)
        size = next((n for n in range(most) if a[ahi - 1 - n] != b[bhi - 1 - n]), most)
        return Match(ahi - size, bhi - size, size) if size else Match(alo, blo, 0)


def _opcodes(a, b, budget=None):
    if a == b:
        return [("equal", 0, len(a), 0, len(b))] if a else []
    return _Matcher(a, b, budget or [_DIFF_PAIRS]).get_opcodes()


def _windowed(a, b, emit, budget=None):
    """Word diff of two long token lists, a window at a time."""
    budget = budget or [_DIFF_PAIRS]
    i = j = 0
    limit = 3 * _WINDOW // 4
    # stop once either side is used up: what is left is then only removed or only added
    while i < len(a) and j < len(b) and (len(a) - i > _WINDOW or len(b) - j > _WINDOW):
        x, y = a[i:i + _WINDOW], b[j:j + _WINDOW]
        ops = _opcodes(x, y, budget)
        # commit up to the last real match in the first three quarters; the rest is re-diffed
        cut = next((n for n in range(len(ops) - 1, -1, -1)
                    if ops[n][0] == "equal" and min(ops[n][2], limit) - ops[n][1] >= 3), None)
        if cut is None:
            half = len(x) // 2 or 1
            emit("removed", a[i:i + half])
            i += half
            continue
        _, i1, i2, j1, _ = ops[cut]
        size = min(i2, limit) - i1
        for op, i1, i2, j1, j2 in [*ops[:cut], ("equal", i1, i1 + size, j1, j1 + size)]:
            emit("equal", x[i1:i2]) if op == "equal" else (emit("removed", x[i1:i2]), emit("added", y[j1:j2]))
        i, j = i + i2, j + j2
    x, y = a[i:], b[j:]
    for op, i1, i2, j1, j2 in _opcodes(x, y, budget):
        emit("equal", x[i1:i2]) if op == "equal" else (emit("removed", x[i1:i2]), emit("added", y[j1:j2]))


def _diff_segments(original, compressed):
    segments = []
    budget = [_DIFF_PAIRS]

    def add(kind, toks):
        text = "".join(toks)
        if not text:
            return
        kind = "kept" if kind == "equal" else kind
        if segments and segments[-1]["kind"] == kind:
            segments[-1]["text"] += text
        else:
            segments.append({"kind": kind, "text": text})

    if original == compressed:
        add("kept", original)
        return segments
    a = _DIFF_TOKEN.findall(original)
    b = _DIFF_TOKEN.findall(compressed)
    if len(a) <= _LONG_DIFF_TOKENS:
        for op, i1, i2, j1, j2 in _opcodes(a, b, budget):
            if op == "equal":
                add("kept", a[i1:i2])
            else:
                add("removed", a[i1:i2])
                add("added", b[j1:j2])
        return segments

    old = [s for s in _SENTENCE.findall(original) if s]
    new = [s for s in _SENTENCE.findall(compressed) if s]
    # compare sentences without trailing space, so a removed neighbour does not make one look changed
    for op, i1, i2, j1, j2 in _opcodes([s.rstrip() for s in old], [s.rstrip() for s in new], budget):
        if op == "equal":
            for was, now in zip(old[i1:i2], new[j1:j2]):
                if was == now:
                    add("kept", was)
                else:
                    add("kept", was.rstrip())
                    add("removed", _gap(was))
                    add("added", _gap(now))
            continue
        _windowed(_DIFF_TOKEN.findall("".join(old[i1:i2])), _DIFF_TOKEN.findall("".join(new[j1:j2])), add, budget)
    return segments


def compress(text, protected_spans=(), language=None):
    if language is None:
        from .language import detect

        language = detect(text)
    spans = _merge_spans([(s["start"], s["end"]) for s in protected_spans], len(text))

    # units: {"text", "protected"}
    units, pos = [], 0
    for s, e in spans:
        units.extend(_sentence_units(text[pos:s]))
        units.append({"text": text[s:e], "protected": True})
        pos = e
    units.extend(_sentence_units(text[pos:]))

    for u in units:
        if not u["protected"]:
            u["text"] = _strip_filler(u["text"], language)

    seen = SeenSentences()
    sigs = {}
    for i, u in enumerate(units):
        if not u["text"].strip():
            continue
        sig = _signature(u["text"])
        dropped_self, dropped = False, []
        for k in seen.near_duplicates(sig):
            other = units[k]
            if u["protected"] and other["protected"]:
                continue
            if u["protected"]:
                drop = k
            elif other["protected"]:
                drop = i
            else:
                drop = i if sig["n"] <= sigs[k]["n"] else k
            if drop == i:
                dropped_self = True
                break
            dropped.append(k)
            units[k]["text"] = _whitespace_only(units[k]["text"])
        for k in dropped:
            seen.remove(k, sigs[k])
        if dropped_self:
            u["text"] = _whitespace_only(u["text"])
        else:
            seen.add(i, sig)
            sigs[i] = sig

    # merge consecutive unprotected units, normalize whitespace per run
    pieces, run = [], ""
    for u in units:
        if u["protected"]:
            pieces.append(_normalize_whitespace(run))
            pieces.append(u["text"])
            run = ""
        else:
            run += u["text"]
    pieces.append(_normalize_whitespace(run).rstrip(" \t"))
    compressed = "".join(pieces)

    segments = _diff_segments(text, compressed)
    removed = [s["text"].strip() for s in segments if s["kind"] == "removed" and s["text"].strip()]
    return {
        "compressed": compressed,
        "segments": segments,
        "removed": removed,
        "protected": protected_stats(text, spans, compressed),
    }


def protected_stats(text, spans, compressed):
    """Count protected spans whose exact text survives, in order, in the output."""
    texts = [text[s:e] for s, e in spans]
    cursor, intact = 0, 0
    for ptxt in texts:
        idx = compressed.find(ptxt, cursor)
        if idx >= 0:
            intact += 1
            cursor = idx + len(ptxt)
    return {"total": len(texts), "intact": intact}


def _sentence_units(chunk):
    return [{"text": u[2], "protected": False} for u in sentence_units(chunk)]


def _whitespace_only(s):
    # keep a paragraph break if the dropped sentence ended one
    return "\n" if s.endswith("\n") else ""
