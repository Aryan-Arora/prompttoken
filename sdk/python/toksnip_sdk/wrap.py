"""Wrap an OpenAI or Anthropic client so long prompt text is compressed before it is sent.

Only plain-text parts of the chosen roles are touched (user messages by default), and only when they
are at least `min_chars` long. System prompts are never touched, and in cache-aware mode (the
default) neither is anything a provider can serve from its prompt cache: see messages.py.
If Toksnip fails, the original text is sent (set `on_error="raise"` to stop instead).

Works with the sync and async clients (OpenAI / AsyncOpenAI, Anthropic / AsyncAnthropic), and with
OpenAI's Chat Completions and Responses APIs. `wrapped.toksnip_stats` counts the tokens and the
estimated money saved by compression and by the provider's cache.
"""
import inspect

from .messages import Compressor, Stats  # noqa: F401  (Stats is part of the public API)


class _Proxy:
    """Forwards every attribute to the wrapped object, except the ones overridden."""

    def __init__(self, target, **overrides):
        self._target, self._overrides = target, overrides

    def __getattr__(self, name):
        if name in self._overrides:
            return self._overrides[name]
        return getattr(self._target, name)


def _patched(original, squeeze, kind):
    """A create() that rewrites the request body, calls the original, and records usage."""

    def note(model, reply):
        try:
            squeeze.record_usage(model, getattr(reply, "usage", None))
        except Exception:  # usage bookkeeping must never break a call
            pass
        return reply

    if inspect.iscoroutinefunction(original):
        async def create(*args, **kwargs):
            kwargs = squeeze.body(kind, kwargs)
            return note(kwargs.get("model"), await original(*args, **kwargs))
    else:
        def create(*args, **kwargs):
            kwargs = squeeze.body(kind, kwargs)
            reply = original(*args, **kwargs)
            if inspect.isawaitable(reply):  # an async client whose create is a plain function
                async def finish():
                    return note(kwargs.get("model"), await reply)
                return finish()
            return note(kwargs.get("model"), reply)
    return create


def wrap_openai(client, toksnip, min_chars=500, roles=("user",), on_error="passthrough", cache_aware=True,
                audit_log=None, **options):
    """`client.chat.completions.create(...)` and `client.responses.create(...)` compress long user text
    first. The wrapped client has `.toksnip_stats`."""
    squeeze = Compressor(toksnip, min_chars=min_chars, roles=roles, on_error=on_error, cache_aware=cache_aware,
                         audit_log=audit_log, **options)
    completions = client.chat.completions
    overrides = {"chat": _Proxy(client.chat, completions=_Proxy(
        completions, create=_patched(completions.create, squeeze, "chat")))}
    responses = getattr(client, "responses", None)
    if responses is not None and hasattr(responses, "create"):
        overrides["responses"] = _Proxy(responses, create=_patched(responses.create, squeeze, "responses"))
    return _Proxy(client, toksnip_stats=squeeze.stats, **overrides)


def wrap_anthropic(client, toksnip, min_chars=500, roles=("user",), on_error="passthrough", cache_aware=True,
                   audit_log=None, **options):
    """`client.messages.create(...)` compresses long user text first; `system` is untouched.
    The wrapped client has `.toksnip_stats`."""
    squeeze = Compressor(toksnip, min_chars=min_chars, roles=roles, on_error=on_error, cache_aware=cache_aware,
                         audit_log=audit_log, **options)
    messages_api = client.messages
    return _Proxy(client, toksnip_stats=squeeze.stats,
                  messages=_Proxy(messages_api, create=_patched(messages_api.create, squeeze, "messages")))
