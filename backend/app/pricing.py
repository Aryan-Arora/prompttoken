"""Approximate input-token prices, to turn token counts into money (savings dashboard, weekly email).

Prices are US dollars per million input tokens: (normal input, cached input read). They come from
public price listings as of December 2026 and change often, so treat the money figures as estimates.
Override or add models with the environment variable TOKSNIP_PRICES, a JSON object such as
{"my-model": [1.0, 0.1]}. A cached price of null means "unknown": no caching saving is claimed.

The SDK keeps the same table in sdk/python/toksnip_sdk/pricing.py (a test checks they match).
"""
import json
import os

AS_OF = "2026-12"

PRICES = {
    # OpenAI
    "gpt-5": (1.25, 0.125),
    "gpt-5-mini": (0.25, 0.025),
    "gpt-4o": (2.50, 1.25),
    "gpt-4o-mini": (0.15, 0.075),
    # Anthropic
    "claude-fable-5-2": (8.00, None),
    "claude-opus-5-5": (4.00, 0.20),
    "claude-sonnet-5-5": (2.00, 0.10),
    "claude-haiku-5-5": (0.10, 0.01),
}


def table():
    prices = dict(PRICES)
    raw = os.getenv("TOKSNIP_PRICES")
    if raw:
        try:
            for name, value in json.loads(raw).items():
                normal, cached = (list(value) + [None])[:2]
                prices[str(name)] = (float(normal), None if cached is None else float(cached))
        except (ValueError, TypeError, AttributeError):
            pass  # a bad override is ignored rather than breaking requests
    return prices


def price_for(model):
    """(input, cached) dollars per million tokens for a model name, or None if unknown.
    Dated names such as gpt-5-2026-08-07 match their family by the longest known prefix."""
    if not model:
        return None
    prices = table()
    model = str(model).lower()
    # "-" only: gpt-5.5 is a different (dearer) model from gpt-5, so it must not borrow gpt-5's price.
    matches = [name for name in prices if model == name or model.startswith(name + "-")]
    return prices[max(matches, key=len)] if matches else None


def dollars(tokens, per_million):
    return round(tokens * per_million / 1_000_000, 6)


def presets():
    """Models with a known price, for the dashboard's model picker."""
    return [{"model": name, "per_million": normal, "cached_per_million": cached}
            for name, (normal, cached) in sorted(table().items(), key=lambda item: item[0])]
