"""A tiny word scorer for everyday typed prompts, small enough to run anywhere (numpy only, ~1 MB).

It imitates Microsoft's LLMLingua-2 (a 700 MB BERT model that needs torch): it was trained to predict
LLMLingua-2's keep score for every word, so the same pruning (`lm_pruner.prune`, light, rule sentences
and risky words locked) can run on the hosted website, where torch does not fit. Training:
app/tiny_prose_train.py, on prompts from nvidia/HelpSteer (CC-BY-4.0) and the IFEval development
half. The IFEval held-out half was not used for training or tuning.

Pass mark, written 2026-12-12 BEFORE the held-out run (app/tiny_prose_train.py --evaluate):
  On the IFEval held-out half (n=271, same answering model, cache and scoring as app/prose_eval.py),
  with the shipped combination (light, rule sentences locked, risky words kept):
  * it must meet app/prose.py's pass mark: at least 95% of the uncompressed instruction-following
    score kept, paired 95% interval's lower end at 90% or more, and at least 5% of tokens saved;
  * it is used by `auto` only where LLMLingua-2 is not installed (the hosted site, the MCP package),
    and only if it also saves at least 10% there, since rules-only cleanup saves about 1%;
  * also reported, not part of the pass: agreement with LLMLingua-2's dropped words on held-out
    HelpSteer prompts, and the time per prompt.

Result, 2026-12-12 (results/prose_ifeval_tiny_n271.json): FAILED, not shipped. 16.5% saved, 45.5% of
instructions followed against 49.1% uncompressed: 92.8% retained, interval [85.2, 101.4]. LLMLingua-2
itself, same prompts and locks: 16.5% saved, 100% retained [91.3, 110.3]. Agreement with LLMLingua-2's
dropped words on held-out HelpSteer prompts: 75.2% (a stopword list: 50.9%); about 1 ms per prompt.
The 25% of words it chooses differently are enough to cost instruction following. Retrying on the same
held-out half would be tuning to the test, so the next attempt needs new test prompts. `auto` keeps
rules-only cleanup where LLMLingua-2 is not installed. Model file: app/models/tiny_prose.npz (not
committed; `python -m app.tiny_prose_train --label --train` rebuilds it in about 5 minutes).
"""
import re
import zlib
from functools import lru_cache
from pathlib import Path

MODEL_PATH = Path(__file__).resolve().parent / "models" / "tiny_prose.npz"
BUCKETS = 1 << 15
_WORD = re.compile(r"\S+")
_CORE = re.compile(r"^\W*(.*?)\W*$", re.S)


def _hash(s: str) -> int:
    return zlib.crc32(s.encode("utf-8")) % BUCKETS


def _core(word: str) -> str:
    return _CORE.match(word).group(1).lower()


def _shape(word: str, first: bool, last: bool) -> list[int]:
    core = _core(word)
    return [
        word[:1].isupper(), word.isupper() and len(word) > 1, any(c.isdigit() for c in word),
        word[-1:] in ".!?", word[-1:] in ",;:", word[:1] in "\"'(“", word[-1:] in "\"')”",
        first, last, len(core) <= 2, 3 <= len(core) <= 5, 6 <= len(core) <= 9, len(core) >= 10,
        "-" in word or "/" in word, not core,
    ]


SHAPES = 15


def features(text: str):
    """Per word: hashed ids for (word, previous word, next word, word+previous pair) and shape bits."""
    words = [(m.start(), m.end(), m.group()) for m in _WORD.finditer(text)]
    cores = [_core(w[2]) for w in words]
    ids, shapes = [], []
    for i, (_, _, w) in enumerate(words):
        prev = cores[i - 1] if i else "<s>"
        nxt = cores[i + 1] if i + 1 < len(words) else "</s>"
        sentence_start = i == 0 or words[i - 1][2][-1:] in ".!?:" or "\n" in text[words[i - 1][1]:words[i][0]]
        ids.append([_hash("w:" + cores[i]), _hash("p:" + prev), _hash("n:" + nxt),
                    _hash("b:" + prev + "|" + cores[i]), _hash("s:" + w[-1:] + cores[i][-3:])])
        shapes.append(_shape(w, sentence_start, i + 1 == len(words)))
    return words, ids, shapes


@lru_cache(maxsize=1)
def _weights():
    import numpy as np

    data = np.load(MODEL_PATH)
    return {k: data[k].astype("float32") for k in data.files}


def available() -> bool:
    try:
        import numpy  # noqa: F401
    except ImportError:
        return False
    return MODEL_PATH.is_file()


def predict(text: str):
    """(start, end, score) per word; higher means keep."""
    import numpy as np

    words, ids, shapes = features(text)
    if not words:
        return []
    w = _weights()
    emb = w["emb"][np.asarray(ids)].reshape(len(words), -1)  # (n, 5 * dim)
    x = np.concatenate([emb, np.asarray(shapes, dtype="float32")], axis=1)
    h = np.maximum(0, x @ w["w1"] + w["b1"])
    score = (h @ w["w2"] + w["b2"]).ravel()
    return [(s, e, float(v)) for (s, e, _), v in zip(words, score)]


def scorer(text, device=None):
    """Drop-in for lm_pruner's scorer argument: one (start, end, score) per word."""
    return predict(text)
