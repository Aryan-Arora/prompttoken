"""Sentence selection ranked by meaning (a small reranking model) instead of shared words.

Protocol and pass mark, written BEFORE any run of this module:

  Tuning   Training splits only (SQuAD train, HotpotQA train; app/ranker_dev.py). Any number of
           variants may be tried there. At most two finalists go forward: the best one, and the best
           one that is fast enough to run without a GPU.
  Test     Validation samples with seeds 5 and 6, which no earlier result used. Run once.
  Adopted  On SQuAD, beats query_sentence by at least 2 points of quality retained at medium or
           aggressive, with the paired 95% interval of the difference above zero on BOTH seeds,
           saving no more than 1.5 points fewer tokens; and at that level the mean over seeds is
           no more than 2 points worse than query_sentence on BoolQ and on HotpotQA.
  Speed    To be a product default it must also compress a 1,500-word prompt in under 2 s on CPU.

Selection rules (word budget, protected spans, at least one sentence kept) match
lm_pruner.select_sentences, so only the ranking differs.
"""
import math
import re
from functools import lru_cache

from . import compressor, lm_pruner

CROSS_MODELS = {
    "ce6": "cross-encoder/ms-marco-MiniLM-L-6-v2",
    "ce12": "cross-encoder/ms-marco-MiniLM-L-12-v2",
    "bge": "BAAI/bge-reranker-base",
}
BI_MODELS = {
    "mini": "sentence-transformers/all-MiniLM-L6-v2",
    "bgesmall": "BAAI/bge-small-en-v1.5",
}
# Finalists, frozen after tuning on training data and before the test run.
PRESETS = {
    "rank_best": {"key": "bge", "lex": 0.25, "neighbour": 0.4},
    "rank_small": {"key": "ce12", "hop": 1.0, "lex": 0.5, "neighbour": 0.25},
}
_BGE_PREFIX = "Represent this sentence for searching relevant passages: "


def _device(device=None):
    import torch

    return device or ("mps" if torch.backends.mps.is_available() else "cpu")


@lru_cache(maxsize=4)
def _load(key, device):
    from transformers import AutoModel, AutoModelForSequenceClassification, AutoTokenizer

    cross = key in CROSS_MODELS
    name = CROSS_MODELS[key] if cross else BI_MODELS[key]
    cls = AutoModelForSequenceClassification if cross else AutoModel
    model = cls.from_pretrained(name, use_safetensors=True).to(device).eval()
    return AutoTokenizer.from_pretrained(name), model


def _run_batches(key, device, first, second, batch_size=32):
    import torch

    tok, model = _load(key, device)
    out = [None] * len(first)
    order = sorted(range(len(first)), key=lambda i: len(first[i]) + len(second[i] if second else ""))
    for lo in range(0, len(order), batch_size):
        idx = order[lo:lo + batch_size]
        enc = tok([first[i] for i in idx], [second[i] for i in idx] if second else None,
                  padding=True, truncation=True, max_length=512, return_tensors="pt").to(device)
        with torch.no_grad():
            res = model(**enc)
        if key in CROSS_MODELS:
            vals = torch.sigmoid(res.logits[:, 0]).tolist()
        else:
            h = res.last_hidden_state
            if key == "bgesmall":
                v = h[:, 0]
            else:
                mask = enc["attention_mask"].unsqueeze(-1)
                v = (h * mask).sum(1) / mask.sum(1)
            vals = torch.nn.functional.normalize(v, dim=-1).cpu()
        for i, val in zip(idx, vals):
            out[i] = val
    return out


def relevance(key, query, passages, device=None):
    """One score in [0, 1] per passage. Not cached here: the product must not retain prompt text."""
    device = _device(device)
    if key in CROSS_MODELS:
        return tuple(_run_batches(key, device, [query] * len(passages), list(passages)))
    q = _BGE_PREFIX + query if key == "bgesmall" else query
    vecs = _run_batches(key, device, [q, *passages], None)
    return tuple(max(0.0, float((vecs[0] * v).sum())) for v in vecs[1:])


def sentence_units(text, spans):
    return [
        u for u in compressor.sentence_units(text)
        if u[2].strip() or lm_pruner._overlaps(u[0], u[1], spans)
    ]


def contextualise(units, mode):
    """The text each sentence is scored as. 'lead' adds the paragraph's first sentence (usually
    names the subject), 'prev' adds the previous sentence; both help with 'it' and 'he'."""
    out, lead, prev = [], "", ""
    for _, _, raw in units:
        s = raw.strip()
        if mode == "lead" and lead and s:
            out.append(f"{lead[:200]} {s}")
        elif mode == "prev" and prev and s:
            out.append(f"{prev[-200:]} {s}")
        else:
            out.append(s)
        if s:
            lead = lead or s
            prev = s
        if re.search(r"\n\s*\n", raw):
            lead = prev = ""
    return out


def lexical(sentences, query):
    """The word-overlap score used by query_sentence, scaled to [0, 1]."""
    sets = [set(lm_pruner._terms(s)) for s in sentences]
    df = {}
    for s in sets:
        for t in s:
            df[t] = df.get(t, 0) + 1
    q = set(lm_pruner._terms(query))
    raw = [sum(math.log((len(sets) + 1) / (df.get(t, 0) + 0.5)) for t in q & s) for s in sets]
    top = max(raw, default=0) or 1.0
    return [r / top for r in raw]


def scores_for(units, query, key, context="none", lex=0.0, neighbour=0.0, hop=0.0, device=None, score=None):
    """`score(key, query, passages, device)` replaces the model on this machine (remote_ml.relevance)."""
    score = score or relevance
    sentences = [u[2] for u in units]
    passages = tuple(contextualise(units, context))
    parts = [score(k, query, passages, device) for k in key.split("+")]  # "a+b" averages two models
    scores = [sum(col) / len(parts) for col in zip(*parts)]
    key = key.split("+")[0]
    if hop:
        # Second hop: a sentence may matter because of what the best sentence names, not the question.
        best = max(range(len(scores)), key=scores.__getitem__)
        second = score(key, f"{query} {sentences[best].strip()[:300]}", passages, device)
        scores = [max(a, hop * b) for a, b in zip(scores, second)]
    if lex:
        scores = [a + lex * b for a, b in zip(scores, lexical(sentences, query))]
    if neighbour:
        n = len(scores)
        scores = [s + neighbour * max(scores[i - 1] if i else 0.0, scores[i + 1] if i + 1 < n else 0.0)
                  for i, s in enumerate(scores)]
    return scores


def kept_text(spans, units, scores, ratio, keep_above=None):
    """Drop the lowest-scored sentences up to ratio of the words. With keep_above, a sentence scoring
    at least that is never dropped, so the cut shrinks when everything is relevant."""
    counts = [len(u[2].split()) for u in units]
    total, sentence_count = sum(counts), sum(c > 0 for c in counts)
    locked = [lm_pruner._overlaps(u[0], u[1], spans) for u in units]
    dropped, dropped_words, ceiling = set(), 0, None
    for i in sorted(range(len(units)), key=lambda i: (scores[i], -i)):
        if locked[i] or not counts[i] or len(dropped) >= sentence_count - 1:
            continue
        if keep_above is not None and scores[i] >= keep_above:
            continue
        # never drop a sentence that outscored one kept only for lack of budget
        if ceiling is not None and scores[i] > ceiling:
            break
        if dropped_words + counts[i] > ratio * total:
            ceiling = scores[i]
            continue
        dropped.add(i)
        dropped_words += counts[i]
    retained = [u for i, u in enumerate(units) if i not in dropped]
    kept = compressor.join_kept(units, [i not in dropped for i in range(len(units))])
    if not lm_pruner._overlaps(retained[-1][0], retained[-1][1], spans):
        kept = re.sub(r"[ \t]+$", "", kept)
    return kept


def drop_lowest(text, spans, units, scores, ratio, keep_above=None):
    return lm_pruner._protected_result(text, spans, kept_text(spans, units, scores, ratio, keep_above))


def select(text, query, level="medium", protected_spans=(), key="ce6", ratio=None, keep_above=None, **how):
    ratio = lm_pruner.LEVELS[level] if ratio is None else ratio
    spans = compressor._merge_spans([(s["start"], s["end"]) for s in protected_spans], len(text))
    units = sentence_units(text, spans)
    if len(units) <= 1:
        return lm_pruner._protected_result(text, spans, text)
    return drop_lowest(text, spans, units, scores_for(units, query, key, **how), ratio, keep_above)
