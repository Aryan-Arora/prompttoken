"""Tokenizer registry for local, key-free token counting."""
import os
from functools import lru_cache

# Vercel functions have a read-only home directory. Hugging Face and tiktoken
# may download tokenizer metadata on the first cold start, so their caches must
# use the writable temporary filesystem in hosted runs.
if os.getenv("VERCEL"):
    os.environ.setdefault("HF_HOME", "/tmp/toksnip-huggingface")
    os.environ.setdefault("TIKTOKEN_CACHE_DIR", "/tmp/toksnip-tiktoken")

import tiktoken
from transformers import AutoTokenizer

# TinyLlama's tokenizer is Llama-style BPE and, unlike most Llama checkpoints,
# is not gated behind a Hugging Face access request.
LLAMA_STYLE_MODEL = "TinyLlama/TinyLlama-1.1B-Chat-v1.0"

SUPPORTED = {
    "gpt-4o": {
        "family": "tiktoken", "encoding": "o200k_base",
        "label": "OpenAI GPT-5.x / GPT-4o (o200k_base)",
    },
    "openai-harmony": {
        "family": "tiktoken", "encoding": "o200k_harmony",
        "label": "OpenAI gpt-oss (o200k_harmony)",
    },
    "gpt-3.5-4": {
        "family": "tiktoken", "encoding": "cl100k_base",
        "label": "OpenAI GPT-3.5 / original GPT-4 (cl100k_base)",
    },
    "llama": {
        "family": "hf", "model": LLAMA_STYLE_MODEL,
        "label": "Llama-style comparison (TinyLlama 1.1B)",
    },
    "qwen3": {
        "family": "hf", "model": "Qwen/Qwen3-0.6B",
        "label": "Qwen 3 (Qwen3-0.6B tokenizer)",
    },
    "mistral-v3": {
        "family": "hf", "model": "mistralai/Mistral-7B-Instruct-v0.3",
        "label": "Mistral v3 (Mistral-7B-Instruct-v0.3)",
    },
    "bert": {
        "family": "hf", "model": "google-bert/bert-base-uncased",
        "label": "BERT base uncased (WordPiece)",
    },
    "gpt2": {
        "family": "hf", "model": "openai-community/gpt2",
        "label": "GPT-2 legacy tokenizer",
    },
}


@lru_cache(maxsize=8)
def _tiktoken_encoding(name: str):
    return tiktoken.get_encoding(name)


@lru_cache(maxsize=8)
def _hf_tokenizer(model: str):
    return AutoTokenizer.from_pretrained(model)


def tokenize(text: str, tokenizer_id: str) -> dict:
    """Return {tokens: [{id, text}], count} for one tokenizer."""
    if tokenizer_id not in SUPPORTED:
        raise ValueError(f"unknown tokenizer '{tokenizer_id}'")

    spec = SUPPORTED[tokenizer_id]

    if spec["family"] == "tiktoken":
        enc = _tiktoken_encoding(spec["encoding"])
        ids = enc.encode(text)
        tokens = [{"id": tid, "text": enc.decode([tid])} for tid in ids]
        return {"tokens": tokens, "count": len(tokens)}

    if spec["family"] == "hf":
        tok = _hf_tokenizer(spec["model"])
        ids = tok.encode(text, add_special_tokens=False)
        pieces = tok.convert_ids_to_tokens(ids)
        # Common BPE tokenizers expose visible whitespace markers. Swap them
        # back so the highlighter remains readable across model families.
        tokens = [
            {"id": tid, "text": piece.replace("▁", " ").replace("Ġ", " ").replace("Ċ", "\n")}
            for tid, piece in zip(ids, pieces)
        ]
        return {"tokens": tokens, "count": len(tokens)}

    raise ValueError(f"unhandled tokenizer family for '{tokenizer_id}'")
