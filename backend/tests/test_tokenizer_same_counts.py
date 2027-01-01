"""Token counts must not change because the website reads vocabularies without `transformers`."""
import os

import pytest

from app import tokenizers

TEXTS = [
    "", "  leading spaces\nand  tabs\t\tCaps HTTP 12345.67",
    "Explain 🌍 and 👩🏽‍💻.\t你好 नमस्ते\n\nCafé",
    "</s><s>[INST] hi [/INST] <|im_start|>user [CLS] [MASK]",
    "def f(x):\n    return x**2  # note\n" + "word " * 900,  # longer than BERT's 512-token limit
]
MODELS = [k for k, v in tokenizers.SUPPORTED.items() if v["family"] == "hf"]


@pytest.mark.parametrize("tokenizer_id", MODELS)
def test_same_tokens_as_transformers(tokenizer_id):
    transformers = pytest.importorskip("transformers")
    model = tokenizers.SUPPORTED[tokenizer_id]["model"]
    bundled = tokenizers.bundled_hf_dir(model)
    try:
        old = transformers.AutoTokenizer.from_pretrained(str(bundled) if bundled.is_dir() else model)
        tokenizers.load(tokenizer_id)
    except (OSError, tokenizers.TokenizerUnavailable):
        if os.getenv("CI"):
            raise
        pytest.skip("this tokenizer is not on this computer and cannot be downloaded")
    for text in TEXTS:
        new = [t["id"] for t in tokenizers.tokenize(text, tokenizer_id)["tokens"]]
        assert new == old.encode(text, add_special_tokens=False), repr(text[:40])
