"""Wrap an OpenAI or Anthropic client so long prompt text is compressed before it is sent.

Only plain-text parts of the chosen roles are touched (user messages by default), and only when they
are at least `min_chars` long. System prompts are left alone so provider prompt caches keep hitting.
If Toksnip fails, the original text is sent (set `on_error="raise"` to stop instead).
"""
from dataclasses import dataclass, field

from .client import ToksnipError


@dataclass
class Stats:
    calls: int = 0
    compressed: int = 0
    tokens_before: int = 0
    tokens_after: int = 0
    errors: list = field(default_factory=list)

    @property
    def tokens_saved(self):
        return self.tokens_before - self.tokens_after


class _Compressor:
    def __init__(self, toksnip, min_chars, roles, on_error, options):
        self.toksnip, self.min_chars, self.roles = toksnip, min_chars, set(roles)
        self.on_error, self.options, self.stats = on_error, options, Stats()

    def text(self, value):
        if not isinstance(value, str) or len(value) < self.min_chars:
            return value
        try:
            result = self.toksnip.compress(value, **self.options)
        except ToksnipError as exc:
            if self.on_error == "raise":
                raise
            self.stats.errors.append(str(exc))
            return value
        counts = next(iter(result.get("tokens", {}).values()), None)
        if counts:
            self.stats.tokens_before += counts["before"]
            self.stats.tokens_after += counts["after"]
        self.stats.compressed += 1
        return result["compressed"]

    def content(self, content):
        if isinstance(content, str):
            return self.text(content)
        if isinstance(content, list):  # content parts: compress the text parts only
            out = []
            for part in content:
                if isinstance(part, dict) and part.get("type") == "text" and isinstance(part.get("text"), str):
                    part = {**part, "text": self.text(part["text"])}
                out.append(part)
            return out
        return content

    def messages(self, messages):
        self.stats.calls += 1
        return [
            {**m, "content": self.content(m.get("content"))}
            if isinstance(m, dict) and m.get("role") in self.roles else m
            for m in messages
        ]


class _Proxy:
    """Forwards every attribute to the wrapped object, except the ones overridden."""

    def __init__(self, target, **overrides):
        self._target, self._overrides = target, overrides

    def __getattr__(self, name):
        if name in self._overrides:
            return self._overrides[name]
        return getattr(self._target, name)


def wrap_openai(client, toksnip, min_chars=500, roles=("user",), on_error="passthrough", **options):
    """`client.chat.completions.create(messages=...)` compresses long messages first.
    The wrapped client has `.toksnip_stats`."""
    squeeze = _Compressor(toksnip, min_chars, roles, on_error, options)
    completions = client.chat.completions

    def create(*args, **kwargs):
        if "messages" in kwargs:
            kwargs["messages"] = squeeze.messages(kwargs["messages"])
        return completions.create(*args, **kwargs)

    chat = _Proxy(client.chat, completions=_Proxy(completions, create=create))
    return _Proxy(client, chat=chat, toksnip_stats=squeeze.stats)


def wrap_anthropic(client, toksnip, min_chars=500, roles=("user",), on_error="passthrough", **options):
    """`client.messages.create(messages=...)` compresses long messages first; `system` is untouched.
    The wrapped client has `.toksnip_stats`."""
    squeeze = _Compressor(toksnip, min_chars, roles, on_error, options)
    messages_api = client.messages

    def create(*args, **kwargs):
        if "messages" in kwargs:
            kwargs["messages"] = squeeze.messages(kwargs["messages"])
        return messages_api.create(*args, **kwargs)

    return _Proxy(client, messages=_Proxy(messages_api, create=create), toksnip_stats=squeeze.stats)
