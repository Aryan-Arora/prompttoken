# toksnip-sdk

Compress long prompts with Toksnip before they reach OpenAI or Anthropic. No dependencies.

```python
from anthropic import Anthropic
from toksnip_sdk import Toksnip, wrap_anthropic

client = wrap_anthropic(Anthropic(), Toksnip(api_key="tks_..."))   # or LocalToksnip()
client.messages.create(model="claude-sonnet-5-5", max_tokens=1024,
                       messages=[{"role": "user", "content": long_document + "\n\nWho signed it?"}])
print(client.toksnip_stats.tokens_saved)
```

`wrap_openai(OpenAI(), ...)` does the same for `chat.completions.create`.

- Only user messages of at least `min_chars` (default 500) are compressed; system prompts are left
  alone so provider prompt caches keep hitting. Change with `roles=` and `min_chars=`.
- Extra keyword arguments go to Toksnip: `method`, `level`, `query`, `protected_spans`.
- If Toksnip fails, the original text is sent and the error is kept in `toksnip_stats.errors`;
  pass `on_error="raise"` to stop instead.
- `LocalToksnip()` compresses on your machine with the `toksnip` package installed
  (`pip install ./backend`): nothing goes to Toksnip and no key is needed.

Install from a checkout: `pip install ./sdk/python`.
