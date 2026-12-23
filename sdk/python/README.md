# toksnip-sdk

Compress long prompts with Toksnip before they reach OpenAI or Anthropic. No dependencies.

## No code changes: the proxy

```bash
pip install toksnip toksnip-sdk        # toksnip = the local engine, so nothing leaves your machine
toksnip-proxy                          # http://127.0.0.1:8787
export OPENAI_BASE_URL=http://127.0.0.1:8787/openai/v1
export ANTHROPIC_BASE_URL=http://127.0.0.1:8787/anthropic
```

Every program that reads those variables (the official SDKs, LangChain, LlamaIndex, most agent
frameworks) now sends compressed prompts. The proxy:

- forwards each request to the real provider with your own provider key, which it never stores or logs;
- changes only the prompt text of chat completions, responses and messages requests; everything
  else, including streaming replies and errors, passes through unchanged;
- if compression fails, sends the original text (the request still goes through);
- listens on 127.0.0.1 only, unless you pass `--host`;
- shows what it saved at `http://127.0.0.1:8787/toksnip/stats`: tokens removed by compression, tokens
  the provider served from its prompt cache, and an estimate in dollars for both.

Without the `toksnip` package it uses the hosted API: set `TOKSNIP_API_KEY` (or pass `--hosted`).

## In code: wrap the client

```python
from anthropic import Anthropic
from toksnip_sdk import LocalToksnip, Toksnip, wrap_anthropic

client = wrap_anthropic(Anthropic(), Toksnip(api_key="tks_..."))   # or LocalToksnip()
client.messages.create(model="claude-sonnet-5-5", max_tokens=1024,
                       messages=[{"role": "user", "content": long_document + "\n\nWho signed it?"}])
print(client.toksnip_stats.as_dict())
```

`wrap_openai(OpenAI(), ...)` does the same for `chat.completions.create` and `responses.create`.
Async clients (`AsyncOpenAI`, `AsyncAnthropic`) work the same way.

## What gets compressed

- Only text of at least `min_chars` (default 500) in messages whose role is in `roles` (default
  `("user",)`). System and developer prompts are never touched.
- **Cache-aware (the default).** Providers cache the start of a request, so the proxy and wrappers
  compress only the new turn: everything up to the last assistant message stays as it is, and so
  does anything at or before an Anthropic `cache_control` marker. Compression and caching then add
  up, and `toksnip_stats.as_dict()["dollars_saved"]` shows both. Pass `cache_aware=False`
  (`--no-cache-aware`) to compress earlier turns too.
- Extra keyword arguments go to Toksnip: `method`, `level`, `query`, `protected_spans`.
- If Toksnip fails, the original text is sent and the error is kept in `toksnip_stats.errors`;
  pass `on_error="raise"` to stop instead.

## Audit log

`audit_log="toksnip-audit.jsonl"` (proxy: `--audit-log FILE`) writes one line per compressed text, on
your machine: time, model, method, what was removed, warnings, and SHA-256 hashes of the text before
and after, so any change can be checked later.

## Money estimates

Dollar figures use approximate list prices (`toksnip_sdk/pricing.py`, as of December 2026). Models not
in the table count tokens but no dollars. Add or correct prices with `TOKSNIP_PRICES`, for example
`TOKSNIP_PRICES='{"my-model": [1.0, 0.1]}'` (dollars per million input tokens, normal and cached).

Install from a checkout: `pip install ./sdk/python`.
