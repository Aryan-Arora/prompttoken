"""Use a separately hosted LLMLingua-2 scorer for typed prompts.

LLMLingua-2 needs torch and a 700 MB model, which do not fit on Vercel, so the hosted website falls back
to rule cleanup for ordinary prompts (about 1-5% saved instead of about 16%). Run `app.ml_service` on a
small server (Dockerfile.ml) and point the API at it:

  TOKSNIP_ML_URL      e.g. https://toksnip-ml.fly.dev
  TOKSNIP_ML_TOKEN    shared secret, the same value as ML_TOKEN on the ML server
  TOKSNIP_ML_TIMEOUT  seconds to wait for a score (default 3)

Only the scores come back; pruning, protected text and the safety checks still run here. If the ML
server is slow or down, requests fall back to rule cleanup at once, and the server is not tried again
for 60 seconds, so an outage never adds a wait to every request. Texts over MAX_CHARACTERS are not sent:
they would run into the timeout and switch the server off for everyone else for those 60 seconds.
"""
import json
import os
import threading
import time
import urllib.error
import urllib.request

COOLDOWN_SECONDS = 60
# Measured on the live 2 GB Fly.io server (2026-12-25): 5,000 characters took 1.7-2.1 s and 7,500 took
# 2.8-3.2 s, against a 3 s timeout.
MAX_CHARACTERS = 5000
_state = {"failed_at": 0.0}
_lock = threading.Lock()


class TooLong(OSError):
    """The text is too long to score in time. Says nothing about the server, so there is no cool-down."""


def configured() -> bool:
    return bool(os.getenv("TOKSNIP_ML_URL") and os.getenv("TOKSNIP_ML_TOKEN"))


def _timeout() -> float:
    try:
        return max(0.5, float(os.getenv("TOKSNIP_ML_TIMEOUT", "3")))
    except ValueError:
        return 3.0


def scorer(text, device=None):
    """The same contract as prose.ll2_scorer: [(start, end, keep probability)] per sub-token.
    Raises OSError when the server cannot be used, which callers already treat as 'no ML here'."""
    if len(text) > MAX_CHARACTERS:
        raise TooLong(f"longer than {MAX_CHARACTERS} characters")
    with _lock:
        if time.monotonic() - _state["failed_at"] < COOLDOWN_SECONDS:
            raise OSError("ML server skipped after a recent failure")
    request = urllib.request.Request(
        os.environ["TOKSNIP_ML_URL"].rstrip("/") + "/score",
        data=json.dumps({"text": text}).encode(), method="POST",
        headers={"Authorization": f"Bearer {os.environ['TOKSNIP_ML_TOKEN']}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=_timeout()) as response:
            scores = json.load(response)["scores"]
        out = [(int(a), int(b), float(p)) for a, b, p in scores]
        if any(not 0 <= a <= b <= len(text) for a, b, _ in out):
            raise ValueError("offsets outside the text")
        return out
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError, TypeError) as exc:
        with _lock:
            _state["failed_at"] = time.monotonic()
        raise OSError(f"ML server unavailable: {exc}") from exc


def reset() -> None:
    with _lock:
        _state["failed_at"] = 0.0
