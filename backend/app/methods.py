"""Compression methods under test, behind one signature:

    fn(text, query, idx, seed, spans) -> compressed text

`query` is the question for query-aware methods (may be empty), `spans` are
protected spans as [{"start", "end"}]. Every method honours `spans`, including
the random control, so protected-span experiments compare like with like.
"""
import random
import re
from functools import lru_cache

from . import compressor, lm_pruner, router

LEVELS = list(lm_pruner.LEVELS)

cached_surprisals = lru_cache(maxsize=8192)(lm_pruner.token_surprisals)
cached_question_surprisals = lru_cache(maxsize=8192)(lm_pruner.question_token_surprisals)


def _random_scorer(seed, idx, level):
    rng = random.Random(f"{seed}-{idx}-{level}")

    def scorer(text):
        return [(m.start(), m.end(), rng.random()) for m in re.finditer(r"\S+", text)]

    return scorer


def build_methods(with_query=True):
    methods = {
        "original": lambda t, q, i, s, sp: t,
        "rule_based": lambda t, q, i, s, sp: compressor.compress(t, sp)["compressed"],
    }
    for lvl in LEVELS:
        if with_query:
            methods[f"query_sentence_{lvl}"] = (
                lambda t, q, i, s, sp, lvl=lvl: lm_pruner.select_sentences(t, q, lvl, sp)["compressed"]
            )
            methods[f"hybrid_{lvl}"] = (
                lambda t, q, i, s, sp, lvl=lvl: lm_pruner.hybrid(
                    t, q, lvl, sp, scorer=lambda text: cached_question_surprisals(text, q))["compressed"]
            )
            methods[f"question_lm_safe_{lvl}"] = (
                lambda t, q, i, s, sp, lvl=lvl: lm_pruner.prune(
                    t, lvl, sp, keep_risky=True,
                    scorer=lambda text: cached_question_surprisals(text, q))["compressed"]
            )
        methods[f"lm_{lvl}"] = (
            lambda t, q, i, s, sp, lvl=lvl: lm_pruner.prune(
                t, lvl, sp, keep_risky=False, scorer=cached_surprisals)["compressed"]
        )
        methods[f"lm_safe_{lvl}"] = (
            lambda t, q, i, s, sp, lvl=lvl: lm_pruner.prune(
                t, lvl, sp, keep_risky=True, scorer=cached_surprisals)["compressed"]
        )
        methods[f"random_drop_{lvl}"] = (
            lambda t, q, i, s, sp, lvl=lvl: lm_pruner.prune(
                t, lvl, sp, keep_risky=False, scorer=_random_scorer(s, i, lvl))["compressed"]
        )
    # Noise-floor control (E4): changes no word, only spacing, so any score change is the answering
    # model reacting to formatting or to run-to-run drift, not to lost content.
    methods["whitespace_only"] = lambda t, q, i, s, sp: _whitespace_perturb(t, s, i, sp)
    for lvl in LEVELS:
        methods[f"router_{lvl}"] = (
            lambda t, q, i, s, sp, lvl=lvl: _routed(t, q, lvl, sp)
        )
    return methods


def _whitespace_perturb(text, seed, idx, spans=()):
    rng = random.Random(f"ws-{seed}-{idx}")
    locked = [(s["start"], s["end"]) for s in spans]

    def widen(m):
        inside = any(a < m.end() and m.start() < b for a, b in locked)
        return "  " if not inside and rng.random() < 0.25 else " "

    return re.sub(r" ", widen, text)


def _routed(text, query, level, spans):
    """Dispatch to the method router.choose() picks; query-aware and rule routes ignore the scorer."""
    pick = router.choose(text, query, level)
    if pick["method"] == "query":
        return lm_pruner.select_sentences(text, query, level, spans)["compressed"]
    if pick["method"] == "rules":
        return compressor.compress(text, spans)["compressed"]
    return lm_pruner.prune(text, level, spans, keep_risky=True, scorer=cached_surprisals)["compressed"]


def family(name):
    for prefix in ("random_drop", "question_lm_safe", "lm_safe", "lm", "query_sentence", "hybrid", "router"):
        if name.startswith(prefix + "_"):
            return prefix
    return name
