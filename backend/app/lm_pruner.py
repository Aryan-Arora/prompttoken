"""Layer 2: model-based pruning.

`lm` method: score every word by its information content (sum of token
surprisal under a small causal LM, in the spirit of LLMLingua) and drop the
least informative words until the level's target is reached. Protected spans
are never touched. With keep_risky=True, words that carry numbers, names,
negations, or constraint words are never dropped either.

`query` method: for RAG-style context trimming, keep the sentences that share
the most (IDF-weighted) vocabulary with a query and drop the rest.

`hybrid` method: spend half of one shared removal budget on query-aware
sentence selection, then fill the rest with risky-word-safe LM pruning inside
the retained sentences. Decisions stay in original-text coordinates so
protected spans do not need to be remapped between stages.

Pure logic takes a `scorer` so it can be tested without a model.
"""
import bisect
import math
import re
from functools import lru_cache

from . import compressor, risk, writing

LM_MODEL = "distilgpt2"
QUESTION_LM_MODEL = "Qwen/Qwen2.5-0.5B-Instruct"
LEVELS = {"light": 0.2, "medium": 0.4, "aggressive": 0.6}
CHUNK = 512
_WORD = re.compile(r"\S+")
_STOP = set(
    "a an the of in on at to for and or is are was were be been by with as from that this "
    "it its which who whom what when where why how did does do has have had not".split()
)


@lru_cache(maxsize=1)
def _load():
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(LM_MODEL)
    model = AutoModelForCausalLM.from_pretrained(LM_MODEL).eval()
    return tok, model


def token_surprisals(text):
    """[(start, end, surprisal_nats)] per LM token. Long text is scored in chunks."""
    import torch

    tok, model = _load()
    enc = tok(text, return_offsets_mapping=True, add_special_tokens=False)
    ids, offsets = enc["input_ids"], enc["offset_mapping"]
    out = []
    for lo in range(0, len(ids), CHUNK):
        chunk = ids[lo:lo + CHUNK]
        inp = torch.tensor([[tok.bos_token_id] + chunk])
        with torch.no_grad():
            logits = model(inp).logits[0, :-1]
        logp = torch.log_softmax(logits.float(), dim=-1)
        sur = -logp[torch.arange(len(chunk)), torch.tensor(chunk)]
        for j, value in enumerate(sur.tolist()):
            out.append((offsets[lo + j][0], offsets[lo + j][1], value))
    return out


@lru_cache(maxsize=1)
def _load_question_lm():
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    device = "mps" if torch.backends.mps.is_available() else "cpu"
    dtype = torch.float16 if device == "mps" else torch.float32
    tok = AutoTokenizer.from_pretrained(QUESTION_LM_MODEL)
    model = AutoModelForCausalLM.from_pretrained(QUESTION_LM_MODEL, dtype=dtype).to(device).eval()
    return tok, model, device


def question_token_surprisals(text, query):
    """Score context tokens with a stronger causal LM conditioned on the question."""
    import torch

    tok, model, device = _load_question_lm()
    prefix = tok(f"Question: {query}\nContext:", add_special_tokens=False)["input_ids"]
    encoded = tok(text, return_offsets_mapping=True, add_special_tokens=False)
    ids, offsets = encoded["input_ids"], encoded["offset_mapping"]
    seed_id = tok.bos_token_id if tok.bos_token_id is not None else tok.eos_token_id
    seed = ([seed_id] if seed_id is not None else []) + prefix
    out = []
    for lo in range(0, len(ids), CHUNK):
        chunk = ids[lo:lo + CHUNK]
        inp = torch.tensor([seed + chunk], device=device)
        with torch.no_grad():
            logits = model(inp).logits[0, len(seed) - 1:len(seed) - 1 + len(chunk)]
        logp = torch.log_softmax(logits.float(), dim=-1)
        sur = -logp[torch.arange(len(chunk), device=device), torch.tensor(chunk, device=device)]
        for j, value in enumerate(sur.tolist()):
            out.append((offsets[lo + j][0], offsets[lo + j][1], value))
    return out


def words_with_scores(text, scorer=token_surprisals):
    words = [
        {"start": m.start(), "end": m.end(), "text": m.group(), "score": 0.0}
        for m in _WORD.finditer(text)
    ]
    starts = [w["start"] for w in words]
    for s, e, surprisal in scorer(text):
        seg = text[s:e]
        first = s + (len(seg) - len(seg.lstrip()))
        i = bisect.bisect_right(starts, first) - 1
        if 0 <= i < len(words) and first < words[i]["end"]:
            words[i]["score"] += surprisal
    return words


def _overlaps(a, b, spans):
    return any(a < e and b > s for s, e in spans)


def sentence_units(text, spans):
    """Sentences with something in them, plus blank ones inside a protected span."""
    return [
        u for u in compressor.sentence_units(text)
        if u[2].strip() or _overlaps(u[0], u[1], spans)
    ]


def _risky_word_mask(text, words):
    keys = risk.risky_tokens(text)
    lowered = {k.lower() for k in keys}
    for k in list(lowered):
        if " " in k:
            lowered.update(k.split())
    mask = []
    for w in words:
        subs = [t.rstrip(".'") for t in risk._WORD.findall(w["text"])]
        mask.append(any(t in keys or t.lower() in lowered for t in subs))
    return mask


def _protected_result(text, spans, compressed):
    result = compressor.protected_stats(text, spans, compressed)
    if result["intact"] != result["total"]:
        compressed = text
        result["intact"] = result["total"]
    segments = compressor._diff_segments(text, compressed)
    return {"compressed": compressed, "segments": segments, "removed": compressor.removed_texts(segments), "protected": result}


def prune(text, level="medium", protected_spans=(), keep_risky=True, scorer=token_surprisals):
    ratio = LEVELS[level]
    spans = compressor.merged(protected_spans, text)
    words = words_with_scores(text, scorer)

    locked = [_overlaps(w["start"], w["end"], spans) for w in words]
    if keep_risky:
        locked = [a or b for a, b in zip(locked, _risky_word_mask(text, words))]

    droppable = [i for i, is_locked in enumerate(locked) if not is_locked]
    n_drop = min(round(ratio * len(words)), len(droppable))
    dropped = set(sorted(droppable, key=lambda i: (words[i]["score"], i))[:n_drop])

    return _protected_result(text, spans, _render_words(text, words, dropped, spans))


_END_PUNCT = re.compile(r"[.!?]+[\"')\]]*$")


def _render_words(text, words, dropped, spans):
    """Join the kept words. When a dropped word ended a sentence, its full stop moves to the last kept
    word, so "It was fine. Next" pruned to "It was Next" becomes "It was. Next" rather than one run-on
    sentence."""
    out, prev_end, prev_kept = [], 0, True
    ending = ""  # sentence-ending punctuation carried by dropped words since the last kept word

    def close_sentence():
        if ending and out and not _END_PUNCT.search(out[-1]) and out[-1][-1:].isalnum():
            out[-1] += ending

    for i, w in enumerate(words):
        sep = text[prev_end:w["start"]]
        locked_sep = _overlaps(prev_end, w["start"], spans)
        if i not in dropped:
            if not prev_kept:
                close_sentence()
            if not out and not locked_sep:
                sep = sep if i == 0 else ""
            elif not prev_kept and not locked_sep:
                sep = "\n" if "\n" in sep else " "
            out.append(sep + w["text"])
            ending = ""
        else:
            if locked_sep:
                out.append(sep)
            m = _END_PUNCT.search(w["text"])
            if m and not compressor._ends_mid_sentence(w["text"] + " ", False):
                ending = m.group().rstrip("\"')]")
        prev_kept = i not in dropped
        prev_end = w["end"]
    if prev_kept or _overlaps(prev_end, len(text), spans):
        out.append(text[prev_end:])
    else:
        close_sentence()
    return "".join(out)


def _terms(s):
    return [w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in _STOP]


# Reworded questions (docs/evidence.md, "Reworded questions"): when the question shares few words
# with the text, the best-matching sentence is a weak guess, so cut less. Tuned on SQuAD validation
# seed 0 and frozen before the test on seeds 1 and 2.
CAREFUL_CONFIDENCE = 0.4  # below this share of the question's weight matched, the cut shrinks in step
CAREFUL_NEIGHBOUR = 0.3   # the sentence before a match, and its paragraph's first, inherit this share
_PARAGRAPH_BREAK = re.compile(r"\n[ \t]*\n")
_GAP_BEFORE = re.compile(r"\s*$")
_GAP_AFTER = re.compile(r"\s*")
_SUFFIXES = ("ational", "ization", "fulness", "iveness", "ations", "ation", "ments", "ment", "ness",
             "ings", "ing", "ions", "ion", "ers", "er", "ies", "ied", "ed", "es", "ly", "s")


def _stem(word):
    """Crude suffix stripping so "invented" meets "invention"; keeps at least four letters."""
    for suffix in _SUFFIXES:
        if len(word) - len(suffix) >= 4 and word.endswith(suffix):
            return word[: -len(suffix)] + ("y" if suffix in ("ies", "ied") else "")
    return word


def comparable(text, query):
    """Whether the question can be matched to the text by shared words. A question in another script
    shares only numbers and names with the text, which is too weak to cut on."""
    script = writing.main_script(text)
    if not script:
        return not writing.main_script(query)
    return script in writing.MATCHED and writing.has_script(query, script)


def select_sentences(text, query, level="medium", protected_spans=(), careful=True):
    """Keep the sentences that match `query`, dropping up to LEVELS[level] of the words.

    careful (the product default) stems words, lets the sentence before a match and the first sentence of
    its paragraph share some of its score, and cuts less when the question matches weakly, which is what a reworded question
    looks like. careful=False is the earlier word-match ranking, kept so recorded results reproduce.
    """
    ratio = LEVELS[level]
    spans = compressor.merged(protected_spans, text)
    units = sentence_units(text, spans)
    if len(units) <= 1:
        return _protected_result(text, spans, text)

    script = writing.main_script(text) if careful else ""
    if careful and not comparable(text, query):
        return _protected_result(text, spans, text)
    norm = _stem if careful else (lambda w: w)
    words_of = (lambda s: writing.terms(s, script)) if script else (lambda s: {norm(t) for t in _terms(s)})
    sets = [words_of(u[2]) for u in units]
    n = len(units)
    df = {}
    for s in sets:
        for t in s:
            df[t] = df.get(t, 0) + 1
    q_terms = words_of(query)
    idf = lambda t: math.log((n + 1) / (df.get(t, 0) + 0.5))
    scores = [sum(idf(t) for t in q_terms & s) for s in sets]
    if careful:
        own = scores[:]
        # The sentence before a match and the first sentence of its paragraph: that is where "It"
        # or "This" in the match usually points back to.
        lead = 0
        for i in range(n):
            if i and _PARAGRAPH_BREAK.search(_GAP_BEFORE.search(units[i - 1][2]).group()
                                             + _GAP_AFTER.match(units[i][2]).group()):
                lead = i
            if i + 1 < n:
                scores[i] = max(scores[i], CAREFUL_NEIGHBOUR * own[i + 1])
            scores[lead] = max(scores[lead], CAREFUL_NEIGHBOUR * own[i])
        confidence = max(own) / (sum(idf(t) for t in q_terms) or 1)
        if confidence < CAREFUL_CONFIDENCE:
            ratio *= confidence / CAREFUL_CONFIDENCE
    counts = [writing.size(u[2]) if script else len(u[2].split()) for u in units]
    return _protected_result(text, spans, drop_low_scored(units, spans, scores, counts, ratio))


def drop_low_scored(units, spans, scores, counts, ratio, keep_above=None):
    """The text left after dropping the lowest-scored sentences, up to `ratio` of the words in `counts`.
    With keep_above, a sentence scoring at least that is never dropped."""
    n, total = len(units), sum(counts)
    sentence_count = sum(count > 0 for count in counts)
    locked = [_overlaps(u[0], u[1], spans) for u in units]
    dropped, dropped_words, ceiling = set(), 0, None
    for i in sorted(range(n), key=lambda i: (scores[i], -i)):
        if locked[i] or not counts[i] or len(dropped) >= sentence_count - 1:
            continue
        if keep_above is not None and scores[i] >= keep_above:
            continue
        # Once a sentence is kept only because it did not fit the budget, never drop a sentence that
        # scored higher: that is how a short answer sentence used to be cut while filler stayed.
        if ceiling is not None and scores[i] > ceiling:
            break
        if dropped_words + counts[i] > ratio * total:
            ceiling = scores[i]
            continue
        dropped.add(i)
        dropped_words += counts[i]
    last = max(i for i in range(n) if i not in dropped)
    kept = compressor.join_kept(units, [i not in dropped for i in range(n)])
    if not _overlaps(units[last][0], units[last][1], spans):
        kept = re.sub(r"[ \t]+$", "", kept)
    return kept


def hybrid(text, query, level="medium", protected_spans=(), scorer=token_surprisals):
    """Query-aware sentence selection followed by safe word pruning.

    Both stages share LEVELS[level] as one word-removal budget. Sentence
    selection may use at most half; word pruning fills the remainder without
    dropping risky words or anything overlapping a protected span.
    """
    ratio = LEVELS[level]
    spans = compressor.merged(protected_spans, text)
    words = words_with_scores(text, scorer)
    if not words:
        return _protected_result(text, spans, text)

    units = [u for u in compressor.sentence_units(text) if u[2].strip()]
    sets = [set(_terms(unit[2])) for unit in units]
    df = {}
    for terms in sets:
        for term in terms:
            df[term] = df.get(term, 0) + 1
    q_terms = set(_terms(query))
    sentence_scores = [
        sum(math.log((len(units) + 1) / (df.get(term, 0) + 0.5)) for term in q_terms & terms)
        for terms in sets
    ]
    sentence_words = [
        [i for i, word in enumerate(words) if unit[0] <= word["start"] < unit[1]]
        for unit in units
    ]

    target = round(ratio * len(words))
    sentence_budget = target // 2
    locked_sentences = [_overlaps(unit[0], unit[1], spans) for unit in units]
    dropped_sentences = set()
    sentence_drop_count, ceiling = 0, None
    for i in sorted(range(len(units)), key=lambda i: (sentence_scores[i], -i)):
        count = len(sentence_words[i])
        if locked_sentences[i] or len(dropped_sentences) >= len(units) - 1:
            continue
        if ceiling is not None and sentence_scores[i] > ceiling:
            break
        if sentence_drop_count + count > sentence_budget:
            ceiling = sentence_scores[i]
            continue
        dropped_sentences.add(i)
        sentence_drop_count += count

    dropped = {
        word_i
        for sentence_i in dropped_sentences
        for word_i in sentence_words[sentence_i]
    }
    remaining = max(0, target - len(dropped))
    risky = _risky_word_mask(text, words)
    word_candidates = [
        i for i, word in enumerate(words)
        if i not in dropped
        and not risky[i]
        and not _overlaps(word["start"], word["end"], spans)
    ]
    dropped.update(
        sorted(word_candidates, key=lambda i: (words[i]["score"], i))[:remaining]
    )

    return _protected_result(text, spans, _render_words(text, words, dropped, spans))
