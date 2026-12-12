"""Compress the text inside OpenAI and Anthropic request bodies. Used by the client wrappers and the proxy.

Cache-aware mode (the default) leaves the part of the request a provider can serve from its prompt
cache alone, and compresses only the new turn:

- system and developer prompts are never touched;
- earlier turns are not touched either (everything up to and including the last assistant message),
  because they are the cached prefix of a conversation;
- Anthropic: nothing at or before the last block marked with `cache_control` is touched.

With cache_aware=False every message whose role is in `roles` is compressed (still never the system
prompt). Compression is deterministic, so a cached prefix compressed the same way each turn keeps
hitting, but cache-aware mode is the safe default.
"""
import hashlib
import json
import threading
import time
from dataclasses import dataclass, field

from . import pricing
from .client import ToksnipError


@dataclass
class Stats:
    calls: int = 0
    compressed: int = 0
    tokens_before: int = 0
    tokens_after: int = 0
    provider_input_tokens: int = 0   # what the provider reported it read, after compression
    cached_tokens: int = 0           # of those, read from the provider's prompt cache
    dollars_saved_compression: float = 0.0
    dollars_saved_cache: float = 0.0
    priced_calls: int = 0            # calls whose model has a known price
    errors: list = field(default_factory=list)

    @property
    def tokens_saved(self):
        return self.tokens_before - self.tokens_after

    @property
    def dollars_saved(self):
        return round(self.dollars_saved_compression + self.dollars_saved_cache, 6)

    def as_dict(self):
        return {
            "calls": self.calls, "compressed": self.compressed,
            "tokens_before": self.tokens_before, "tokens_after": self.tokens_after,
            "tokens_saved": self.tokens_saved,
            "provider_input_tokens": self.provider_input_tokens, "cached_tokens": self.cached_tokens,
            "dollars_saved": {"compression": round(self.dollars_saved_compression, 6),
                              "cache": round(self.dollars_saved_cache, 6), "total": self.dollars_saved,
                              "prices_as_of": pricing.AS_OF, "priced_calls": self.priced_calls},
            "errors": self.errors[-20:],
        }


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _has_cache_control(message):
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(message, dict) and message.get("cache_control"):
        return True
    return isinstance(content, list) and any(isinstance(p, dict) and p.get("cache_control") for p in content)


class Compressor:
    def __init__(self, toksnip, min_chars=500, roles=("user",), on_error="passthrough", cache_aware=True,
                 audit_log=None, **options):
        self.toksnip, self.min_chars, self.roles = toksnip, min_chars, set(roles)
        self.on_error, self.cache_aware, self.options = on_error, cache_aware, options
        self.audit_log = audit_log
        self.stats = Stats()
        self._lock = threading.Lock()  # the proxy serves requests on several threads

    # --- one piece of text -------------------------------------------------------------------------

    def text(self, value, model=None, provider=None):
        if not isinstance(value, str) or len(value) < self.min_chars:
            return value
        try:
            result = self.toksnip.compress(value, **self.options)
        except ToksnipError as exc:
            if self.on_error == "raise":
                raise
            with self._lock:
                self.stats.errors.append(str(exc))
            return value
        compressed = result.get("compressed", value)
        counts = next(iter(result.get("tokens", {}).values()), None)
        price = pricing.price_for(model)
        with self._lock:
            if counts:
                self.stats.tokens_before += counts["before"]
                self.stats.tokens_after += counts["after"]
                if price:
                    self.stats.dollars_saved_compression += pricing.dollars(counts["before"] - counts["after"], price[0])
            self.stats.compressed += 1
        if self.audit_log:
            self._audit(value, compressed, result, counts, model, provider)
        return compressed

    def _audit(self, original, compressed, result, counts, model, provider):
        """One JSON line per compressed text, on this machine only: what was removed and the hashes of
        the text before and after, so any change can be checked later."""
        entry = {
            "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "provider": provider, "model": model,
            "method": (result.get("auto") or {}).get("route") or self.options.get("method", "auto"),
            "original_sha256": _sha(original), "compressed_sha256": _sha(compressed),
            "tokens_before": counts and counts["before"], "tokens_after": counts and counts["after"],
            "removed": result.get("removed", []),
            "warnings": [w.get("code") if isinstance(w, dict) else w for w in result.get("warnings", [])],
        }
        with self._lock, open(self.audit_log, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def content(self, content, model=None, provider=None, text_types=("text",)):
        if isinstance(content, str):
            return self.text(content, model, provider)
        if isinstance(content, list):  # content parts: compress the text parts only
            out = []
            for part in content:
                if (isinstance(part, dict) and part.get("type") in text_types and isinstance(part.get("text"), str)
                        and not part.get("cache_control")):
                    part = {**part, "text": self.text(part["text"], model, provider)}
                out.append(part)
            return out
        return content

    # --- which messages may change -----------------------------------------------------------------

    def _first_editable(self, messages):
        if not self.cache_aware:
            return 0
        start = 0
        for i, m in enumerate(messages):
            if isinstance(m, dict) and (m.get("role") == "assistant" or _has_cache_control(m)):
                start = i + 1
        return start

    def _messages(self, messages, model, provider, text_types=("text",)):
        if not isinstance(messages, list):
            return messages
        with self._lock:
            self.stats.calls += 1
        start = self._first_editable(messages)
        return [
            {**m, "content": self.content(m.get("content"), model, provider, text_types)}
            if i >= start and isinstance(m, dict) and m.get("role") in self.roles
            and m.get("role") not in ("system", "developer") else m
            for i, m in enumerate(messages)
        ]

    # --- request bodies ----------------------------------------------------------------------------

    def openai_chat(self, messages, model=None):
        return self._messages(messages, model, "openai")

    def openai_responses(self, value, model=None):
        """The Responses API `input`: a string, or a list of items with input_text parts."""
        if isinstance(value, str):
            with self._lock:
                self.stats.calls += 1
            return self.text(value, model, "openai")
        return self._messages(value, model, "openai", text_types=("input_text", "text"))

    def anthropic(self, messages, model=None):
        return self._messages(messages, model, "anthropic")

    def body(self, kind, body):
        """Rewrite a parsed request body in place-free fashion; kind is chat, responses or messages."""
        model = body.get("model")
        if kind == "chat" and "messages" in body:
            return {**body, "messages": self.openai_chat(body["messages"], model)}
        if kind == "responses" and "input" in body:
            return {**body, "input": self.openai_responses(body["input"], model)}
        if kind == "messages" and "messages" in body:
            return {**body, "messages": self.anthropic(body["messages"], model)}
        return body

    # --- what the provider reports back ------------------------------------------------------------

    def record_usage(self, model, usage):
        """Read the provider's usage block (OpenAI chat or responses, or Anthropic) for cache savings."""
        if not usage:
            return
        if not isinstance(usage, dict):
            usage = usage.model_dump() if hasattr(usage, "model_dump") else getattr(usage, "__dict__", {})
        details = usage.get("prompt_tokens_details") or usage.get("input_tokens_details") or {}
        if "cache_read_input_tokens" in usage:  # Anthropic: input_tokens excludes cache reads and writes
            cached = usage.get("cache_read_input_tokens") or 0
            total = (usage.get("input_tokens") or 0) + cached + (usage.get("cache_creation_input_tokens") or 0)
        else:
            cached = (details or {}).get("cached_tokens") or 0
            total = usage.get("prompt_tokens") or usage.get("input_tokens") or 0
        price = pricing.price_for(model)
        with self._lock:
            self.stats.provider_input_tokens += total
            self.stats.cached_tokens += cached
            if price:
                self.stats.priced_calls += 1
                if price[1] is not None:
                    self.stats.dollars_saved_cache += pricing.dollars(cached, price[0] - price[1])
