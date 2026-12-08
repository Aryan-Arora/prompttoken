"""Framework-independent Toksnip application services.

FastAPI and MCP both call this module so prompt processing cannot drift between
transports. These functions do not send prompt text to a model API or another
service. Optional local model methods may download model weights on first use.
"""

import time
from typing import Literal

from . import compressor, improved, lint, lm_pruner, logs, prose, ranker, risk, router, tokenizers

CompressionMethod = Literal["rules", "lm", "query", "question_lm", "hybrid", "auto", "logs"]
CompressionLevel = Literal["light", "medium", "aggressive"]


class ServiceInputError(ValueError):
    """The caller supplied an invalid Toksnip operation."""


class ServiceDependencyError(RuntimeError):
    """An optional local dependency required by an operation is unavailable."""


def tokenizer_catalog() -> dict:
    return {
        "tokenizers": list(tokenizers.SUPPORTED.keys()),
        "details": {
            tokenizer_id: {"label": spec["label"]}
            for tokenizer_id, spec in tokenizers.SUPPORTED.items()
        },
    }


def tokenize_prompt(text: str, tokenizer_ids: list[str]) -> dict:
    if not text:
        raise ServiceInputError("text must not be empty")
    if not tokenizer_ids:
        raise ServiceInputError("tokenizers must not be empty")

    results = {}
    for tokenizer_id in tokenizer_ids:
        try:
            results[tokenizer_id] = tokenizers.tokenize(text, tokenizer_id)
        except ValueError as exc:
            raise ServiceInputError(str(exc)) from exc
    return {"results": results}


def analyze_prompt(text: str, tokenizer_ids: list[str]) -> dict:
    """Return tokenization and lint evidence without changing or storing text."""
    tokenized = tokenize_prompt(text, tokenizer_ids)
    return {
        **tokenized,
        "lint": lint.lint(text),
        "processing": {
            "local": True,
            "stored": False,
            "forwarded": False,
        },
    }


def lint_prompt(text: str) -> dict:
    return lint.lint(text)


def _auto_compress(text: str, spans: list[dict], level: str, query: str) -> dict:
    """Route to the method the benchmarks support for this prompt, with rule sentences protected.

    The route comes from router.choose with the broader math detector; sentences phrased as
    directives are locked automatically. The reported `protected` counts cover only the caller's own
    spans; automatically locked rules are reported separately under `auto`.
    """
    if logs.looks_like_log(text):
        result = logs.preview(text, level, spans)
        result["auto"] = {"route": "logs", "rules_locked": {"total": 0, "intact": 0},
                          "reason": "This looks like a log: repeated lines were collapsed; every distinct "
                                    "warning and error message is kept."}
        return result
    rules = improved.rule_spans(text)
    locked = list(spans) + rules
    pick = router.choose(text, query, level, detector=router.looks_like_math_v2)
    route, reason = pick["method"], pick["reason"]
    sentence_ranker = None
    if route == "query":
        # The meaning-based ranker passed its test only at aggressive (docs/evidence.md), so the
        # other levels, and installs without the ML packages or model, keep word matching.
        result, sentence_ranker = None, "words"
        if level == "aggressive":
            try:
                result = ranker.select(text, query, level, locked, **ranker.PRESETS["rank_small"])
                sentence_ranker = "meaning"
            except (ImportError, OSError):
                pass
        if result is None:
            result = lm_pruner.select_sentences(text, query, level, locked)
    elif route == "lm":
        # Only LLMLingua-2 at light passed the instruction-following test (docs/evidence.md), so
        # ordinary prompts use it whatever level was asked for.
        try:
            result = lm_pruner.prune(text, "light", locked, keep_risky=True, scorer=prose.ll2_scorer)
            reason = ("Ordinary prompt: light word pruning with LLMLingua-2, the only method that kept "
                      "instruction following in testing. Stronger levels did not pass.")
        except (ImportError, OSError):
            route = "rules"
            reason = ("The word-pruning route needs the local ML packages and model, which are not "
                      "available, so only rule cleanup was applied.")
            result = compressor.compress(text, locked)
    else:
        result = compressor.compress(text, locked)

    def count(items):
        merged = compressor._merge_spans([(i["start"], i["end"]) for i in items], len(text))
        return compressor.protected_stats(text, merged, result["compressed"])

    result["protected"] = count(spans)
    result["auto"] = {"route": route, "reason": reason, "rules_locked": count(rules)}
    if sentence_ranker:
        result["auto"]["ranker"] = sentence_ranker
    return result


def compress_prompt(
    text: str,
    protected_spans: list[dict] | None = None,
    tokenizer_ids: list[str] | None = None,
    method: CompressionMethod = "rules",
    level: CompressionLevel = "medium",
    keep_risky: bool = True,
    query: str = "",
) -> dict:
    """Create a compression preview; never forwards or applies the result."""
    if not text:
        raise ServiceInputError("text must not be empty")

    spans = protected_spans or []
    selected_tokenizers = ["gpt-4o", "llama"] if tokenizer_ids is None else tokenizer_ids
    start = time.perf_counter()
    try:
        if method == "auto":
            result = _auto_compress(text, spans, level, query)
        elif method == "lm":
            result = lm_pruner.prune(text, level, spans, keep_risky)
        elif method == "query":
            if not query.strip():
                raise ServiceInputError("query is required for method 'query'")
            result = lm_pruner.select_sentences(text, query, level, spans)
        elif method in ("question_lm", "hybrid"):
            if not query.strip():
                raise ServiceInputError(f"query is required for method '{method}'")
            scorer = lambda value: lm_pruner.question_token_surprisals(value, query)
            if method == "hybrid":
                result = lm_pruner.hybrid(text, query, level, spans, scorer=scorer)
            else:
                result = lm_pruner.prune(
                    text, level, spans, keep_risky=True, scorer=scorer
                )
        elif method == "logs":
            result = logs.preview(text, level, spans)
        elif method == "rules":
            result = compressor.compress(text, spans)
        else:
            raise ServiceInputError(f"unknown compression method: {method}")
    except ImportError as exc:
        raise ServiceDependencyError(
            "Model-based compression needs: pip install -r requirements-ml.txt"
        ) from exc

    latency_ms = round((time.perf_counter() - start) * 1000, 2)
    # The word-level risk scan is for prose; logs have their own guarantee (no distinct warning or
    # error message is dropped) and scanning thousands of removed values would be slow and noisy.
    is_log = method == "logs" or result.get("auto", {}).get("route") == "logs"
    result["lost"] = [] if is_log else risk.find_lost(result["compressed"], result["segments"])

    counts = {}
    for tokenizer_id in selected_tokenizers:
        try:
            before = tokenizers.tokenize(text, tokenizer_id)["count"]
            after = tokenizers.tokenize(result["compressed"], tokenizer_id)["count"]
        except ValueError as exc:
            raise ServiceInputError(str(exc)) from exc
        saved = before - after
        counts[tokenizer_id] = {
            "before": before,
            "after": after,
            "saved": saved,
            "saved_pct": round(100 * saved / before, 1) if before else 0.0,
        }

    if result["protected"]["intact"] != result["protected"]["total"]:
        raise RuntimeError("protected-span invariant failed")

    return {
        **result,
        "tokens": counts,
        "latency_ms": latency_ms,
    }
