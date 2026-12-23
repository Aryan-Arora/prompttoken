"""Improvement candidates, added next to the existing methods (which are left unchanged).

Success thresholds, written BEFORE any evaluation run. Evaluation uses seeds 3 and later, which no
earlier result used. A method is "adopted" only if it passes; otherwise it stays a candidate.

  bm25 / bm25_nb  (better sentence ranking, optionally favouring neighbours of good sentences)
        SQuAD: beats query_sentence by at least 2 points of quality retained at medium or
        aggressive, with a paired 95% interval of the difference above zero, token savings within
        1.5 points; and BoolQ loses no more than 2 points at the same level.
  lm_safe_qlock   (lm_safe, with words that repeat the question locked)
        SQuAD: beats lm_safe by at least 2 points, paired interval above zero.
  *_guard         (rule-like sentences are locked automatically)
        Synthetic security prompts: all rules kept, and SQuAD tokens saved drops by no more than
        3 points compared with the unguarded method.
  router2         (better math detector; see app/router.py)
        Lower miss rate on GSM8K test problems than router, at most 2% of SQuAD passages flagged.
"""
import math
import re

from . import compressor, lm_pruner

K1, B = 1.2, 0.75
NEIGHBOUR_WEIGHT = 0.5

# Sentences that read like an instruction the answerer must follow. Ordinary prose that merely
# contains "only" or "never" is not matched unless it is phrased as a directive.
_DIRECTIVE = re.compile(
    r"^\s*(?:[-*•]\s*|\d+[.)]\s*)?(?:please,?\s+)?"
    r"(?:never|always|do not|don't|dont|only|avoid|refuse|ensure|make sure|you must|you should|"
    r"you may not|you are not|must|under no circumstances)\b"
    r"|\b(?:you must|must not|must never|should never|may not|is forbidden|is prohibited)\b",
    re.I,
)


def _sentences(text, spans):
    return [
        u for u in compressor.sentence_units(text)
        if u[2].strip() or lm_pruner._overlaps(u[0], u[1], spans)
    ]


def bm25_scores(sentences, query):
    docs = [lm_pruner._terms(s) for s in sentences]
    n = len(docs)
    avg = sum(map(len, docs)) / n or 1.0
    df = {}
    for d in docs:
        for t in set(d):
            df[t] = df.get(t, 0) + 1
    q = set(lm_pruner._terms(query))
    scores = []
    for d in docs:
        total = 0.0
        for t in q:
            tf = d.count(t)
            if tf:
                idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                total += idf * tf * (K1 + 1) / (tf + K1 * (1 - B + B * len(d) / avg))
        scores.append(total)
    return scores


def with_neighbours(scores, weight=NEIGHBOUR_WEIGHT):
    n = len(scores)
    return [s + weight * max(scores[i - 1] if i else 0.0, scores[i + 1] if i + 1 < n else 0.0)
            for i, s in enumerate(scores)]


def select_bm25(text, query, level="medium", protected_spans=(), neighbours=False):
    """Same word budget and rules as lm_pruner.select_sentences, with BM25 ranking."""
    ratio = lm_pruner.LEVELS[level]
    spans = compressor._merge_spans([(s["start"], s["end"]) for s in protected_spans], len(text))
    units = _sentences(text, spans)
    if len(units) <= 1:
        return lm_pruner._protected_result(text, spans, text)
    scores = bm25_scores([u[2] for u in units], query)
    if neighbours:
        scores = with_neighbours(scores)
    counts = [len(u[2].split()) for u in units]
    total, sentence_count = sum(counts), sum(c > 0 for c in counts)
    locked = [lm_pruner._overlaps(u[0], u[1], spans) for u in units]
    dropped, dropped_words = set(), 0
    for i in sorted(range(len(units)), key=lambda i: (scores[i], -i)):
        if locked[i] or not counts[i] or len(dropped) >= sentence_count - 1:
            continue
        if dropped_words + counts[i] > ratio * total:
            continue
        dropped.add(i)
        dropped_words += counts[i]
    retained = [u for i, u in enumerate(units) if i not in dropped]
    kept = "".join(u[2] for u in retained)
    if not lm_pruner._overlaps(retained[-1][0], retained[-1][1], spans):
        kept = re.sub(r"[ \t]+$", "", kept)
    return lm_pruner._protected_result(text, spans, kept)


def overlap_spans(text, query):
    """Spans of the words that repeat a content term of the question."""
    terms = set(lm_pruner._terms(query))
    return [{"start": m.start(), "end": m.end()} for m in re.finditer(r"\S+", text)
            if terms.intersection(lm_pruner._terms(m.group()))]


def prune_qlock(text, query, level="medium", protected_spans=(), scorer=lm_pruner.token_surprisals):
    spans = list(protected_spans) + overlap_spans(text, query)
    return lm_pruner.prune(text, level, spans, keep_risky=True, scorer=scorer)


def rule_spans(text):
    """Character spans of sentences or lines phrased as directives."""
    spans = []
    for m in re.finditer(r"[^.!?\n]+[.!?]*", text):
        piece = m.group()
        if piece.strip() and _DIRECTIVE.search(piece):
            lead = len(piece) - len(piece.lstrip())
            spans.append({"start": m.start() + lead, "end": m.start() + len(piece.rstrip())})
    return spans


# --- Instruction locking for the live Auto route -------------------------------------------------
# rule_spans above is frozen because recorded benchmarks used it. The Auto route needs a wider net:
# the 2026-12-14 simulation found the question route dropped "Answer only from the context." in 36 of
# 136 support-bot prompts, because the directive word was not the first word of the sentence.
_INSTRUCTION = re.compile(
    r"\b(?:answer|respond|reply|use|rely|cite|refer|stick)\s+(?:\w+\s+)?only\b"
    r"|\bonly\s+(?:answer|respond|reply|use|from|based on|using|with|in|if|when)\b"
    r"|\bif\b[^.?!\n]*,\s*(?:just\s+)?(?:say|respond|reply|answer|tell|return|output|write)\b"
    r"|^\s*(?:you are|you're|act as|your (?:role|task|job|goal) is|as an? \w+(?: \w+)?,)\b"
    r"|\b(?:do not|don't|never|must not|should not|shouldn't|cannot|can't)\s+(?:ever\s+)?"
    r"(?:reveal|share|mention|include|use|make|guess|invent|disclose|output|say|add|change|answer|respond|"
    r"provide|give|repeat|discuss|speculate|assume|exceed|go|leave|remove|translate|apologi[sz]e)\b"
    r"|\b(?:respond|reply|answer|write|output|return|format)\s+(?:\w+\s+)?(?:in|as|using)\s+"
    r"(?:json|yaml|xml|markdown|a table|a list|bullet|plain text|english|spanish|french|german|hindi|"
    r"one|two|three|\d+)\b"
    r"|\b(?:no more than|at most|under|fewer than|less than|exactly|maximum of|max)\s+\d+\s+"
    r"(?:words|sentences|characters|bullets|bullet points|lines|paragraphs|items|tokens)\b",
    re.I | re.M,
)
# A line that introduces the material to work on ("Context:", "### Document"). Everything before it
# in a prompt is the instruction block, which is locked whole.
_MATERIAL_HEADER = re.compile(
    r"^[ \t]*(?:#+[ \t]*|\*\*)?(?:context|contexts|document|documents|passage|passages|article|text|transcript|"
    r"data|input|reference|references|sources?|knowledge base|background|email|notes)(?:\*\*)?[ \t]*:?[ \t]*(?:\*\*)?",
    re.I | re.M,
)
MAX_PREAMBLE = 3000


def has_material_block(text):
    """True if the text is instructions followed by a "Context:"-style block of material."""
    for m in _MATERIAL_HEADER.finditer(text[:MAX_PREAMBLE + 200]):
        if m.start() > 0 and re.search(r"\w", text[:m.start()]):
            return True
    return False


def instruction_spans(text):
    """Spans the Auto route must never drop: directive sentences (rule_spans), sentences that set a
    constraint anywhere in them, and the instruction block that precedes a "Context:"-style header."""
    spans = rule_spans(text)
    for m in re.finditer(r"[^.!?\n]+[.!?]*", text):
        piece = m.group()
        if piece.strip() and _INSTRUCTION.search(piece):
            lead = len(piece) - len(piece.lstrip())
            spans.append({"start": m.start() + lead, "end": m.start() + len(piece.rstrip())})
    for m in _MATERIAL_HEADER.finditer(text[:MAX_PREAMBLE + 200]):
        line_end = text.find("\n", m.start())
        line = text[m.start(): line_end if line_end >= 0 else len(text)]
        # a header line is short ("Context:"), or a label followed by the material ("Context: ...")
        if m.start() == 0 or not re.search(r"\w", text[:m.start()]):
            continue
        if len(line.strip()) > 40 and ":" not in line[:40]:
            continue
        if m.start() <= MAX_PREAMBLE:
            spans.append({"start": 0, "end": m.end()})
        break
    return spans
