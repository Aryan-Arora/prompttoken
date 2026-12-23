"""Compress prompts with Toksnip before they reach a model provider.

    from openai import OpenAI
    from toksnip_sdk import Toksnip, wrap_openai

    client = wrap_openai(OpenAI(), Toksnip(api_key="tks_..."))
    client.chat.completions.create(model=..., messages=[...])   # long user messages are compressed

Use LocalToksnip() instead of Toksnip(...) to compress on this machine with an installed `toksnip`
package: nothing is sent to Toksnip, and no key is needed.

No code changes at all: run `toksnip-proxy` and point OPENAI_BASE_URL / ANTHROPIC_BASE_URL at it.
"""
from .client import LocalToksnip, Toksnip, ToksnipError
from .messages import Compressor, Stats
from .wrap import wrap_anthropic, wrap_openai

__all__ = ["Compressor", "LocalToksnip", "Stats", "Toksnip", "ToksnipError", "wrap_anthropic", "wrap_openai"]
