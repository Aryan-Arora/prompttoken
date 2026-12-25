"""Use separately hosted models: LLMLingua-2 for typed prompts and the reranker for documents.

They need torch and about 800 MB of models, which do not fit on Vercel, so without them the website
falls back to rule cleanup for ordinary prompts (about 1-5% saved instead of about 16%) and to word
matching for documents. Run `app.ml_service` on a small server (Dockerfile.ml) and point the API at it:

  TOKSNIP_ML_URL           e.g. https://toksnip-ml.fly.dev
  TOKSNIP_ML_TOKEN         shared secret, the same value as ML_TOKEN on the ML server
  TOKSNIP_ML_TIMEOUT       seconds to wait for a typed prompt's scores (default 3)
  TOKSNIP_ML_RANK_TIMEOUT  seconds to wait for one ranking of a document (default 6; a document needs two)

Only the scores come back; pruning, protected text and the safety checks still run here. If the ML
server is slow or down, requests fall back at once, and that model is not tried again for 60 seconds,
so an outage never adds a wait to every request. The two models cool down separately: a document that
took too long must not switch off typed prompts.
"""
import json
import math
import os
import threading
import time
import urllib.error
import urllib.request

COOLDOWN_SECONDS = 60
# Longer documents would take too long on a small CPU server, so they keep word matching.
MAX_PASSAGES = 400
MAX_RANK_CHARACTERS = 60_000
_failed_at: dict[str, float] = {}
_lock = threading.Lock()


def configured() -> bool:
    return bool(os.getenv("TOKSNIP_ML_URL") and os.getenv("TOKSNIP_ML_TOKEN"))


def _seconds(name: str, default: float) -> float:
    try:
        return max(0.5, float(os.getenv(name, default)))
    except ValueError:
        return default


def _call(path: str, body: dict, timeout: float, parse):
    """Send one request and return parse(reply["scores"]). Raises OSError when the server cannot be
    used, which callers already treat as 'no ML here'."""
    with _lock:
        failed = _failed_at.get(path)
        if failed is not None and time.monotonic() - failed < COOLDOWN_SECONDS:
            raise OSError("ML server skipped after a recent failure")
    request = urllib.request.Request(
        os.environ["TOKSNIP_ML_URL"].rstrip("/") + path, data=json.dumps(body).encode(), method="POST",
        headers={"Authorization": f"Bearer {os.environ['TOKSNIP_ML_TOKEN']}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return parse(json.load(response)["scores"])
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError, TypeError) as exc:
        with _lock:
            _failed_at[path] = time.monotonic()
        raise OSError(f"ML server unavailable: {exc}") from exc


def scorer(text, device=None):
    """The same contract as prose.ll2_scorer: [(start, end, keep probability)] per sub-token."""
    def parse(scores):
        out = [(int(a), int(b), float(p)) for a, b, p in scores]
        if any(not 0 <= a <= b <= len(text) for a, b, _ in out):
            raise ValueError("offsets outside the text")
        return out

    return _call("/score", {"text": text}, _seconds("TOKSNIP_ML_TIMEOUT", 3.0), parse)


def relevance(key, query, passages, device=None):
    """The same contract as ranker.relevance: one score in [0, 1] per passage."""
    if len(passages) > MAX_PASSAGES or len(query) + sum(map(len, passages)) > MAX_RANK_CHARACTERS:
        raise OSError("document too long for the hosted ranker")  # not a failure: no cool-down

    def parse(scores):
        out = tuple(float(s) for s in scores)
        if len(out) != len(passages) or any(not (math.isfinite(s) and 0 <= s <= 1) for s in out):
            raise ValueError("wrong scores")
        return out

    return _call("/relevance", {"key": key, "query": query, "passages": list(passages)},
                 _seconds("TOKSNIP_ML_RANK_TIMEOUT", 6.0), parse)


def reset() -> None:
    with _lock:
        _failed_at.clear()
