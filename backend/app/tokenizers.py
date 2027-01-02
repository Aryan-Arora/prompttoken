"""Tokenizer registry for local, key-free token counting."""
import os
from functools import lru_cache
from pathlib import Path

# Vocabulary files shipped inside the package (the PyPI wheel and the Docker image put them here with
# `python -m app.prefetch --bundle`; a git checkout has none). With them, the default counters work
# with no network at all, on the first run too.
BUNDLED_VOCAB = Path(os.getenv("TOKSNIP_VOCAB_DIR") or Path(__file__).resolve().parent / "vocab")
if (BUNDLED_VOCAB / "tiktoken").is_dir():
    # tiktoken looks files up in this directory by a hash of their download address and checks their
    # SHA-256, so bundled files are used only if they are exactly the published ones.
    os.environ.setdefault("TIKTOKEN_CACHE_DIR", str(BUNDLED_VOCAB / "tiktoken"))

# Vercel functions have a read-only home directory. Hugging Face and tiktoken
# may download tokenizer metadata on the first cold start, so their caches must
# use the writable temporary filesystem in hosted runs.
if os.getenv("VERCEL"):
    os.environ.setdefault("HF_HOME", "/tmp/toksnip-huggingface")
    os.environ.setdefault("TIKTOKEN_CACHE_DIR", "/tmp/toksnip-tiktoken")

import tiktoken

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


OFFLINE_DEFAULT = "gpt-4o"


class TokenizerUnavailable(RuntimeError):
    """A tokenizer's vocabulary file is not on this computer and could not be downloaded."""


def _unavailable(tokenizer_id: str) -> TokenizerUnavailable:
    label = SUPPORTED[tokenizer_id]["label"]
    return TokenizerUnavailable(
        f"The {label} tokenizer is not on this computer yet and could not be downloaded "
        "(no internet connection?). Connect once, or run `toksnip-prefetch` while online, "
        f"or count with '{OFFLINE_DEFAULT}'."
    )


@lru_cache(maxsize=8)
def _tiktoken_encoding(name: str):
    return tiktoken.get_encoding(name)


def bundled_hf_dir(model: str) -> Path:
    return BUNDLED_VOCAB / "hf" / model.replace("/", "--")


@lru_cache(maxsize=8)
def _hf_tokenizer(model: str):
    # Read with the small `tokenizers` library, not `transformers`: that one brings numpy and made the
    # hosted bundle so large that Vercel installed every package again each time a server started.
    from tokenizers import Tokenizer

    path = bundled_hf_dir(model) / "tokenizer.json"
    if not path.is_file():
        from huggingface_hub import hf_hub_download

        try:
            path = hf_hub_download(model, "tokenizer.json")
        except Exception as exc:  # its connection errors are not all OSErrors, which load() expects
            raise OSError(f"could not download the tokenizer for {model}") from exc
    tok = Tokenizer.from_file(str(path))
    # A vocabulary file can carry the model's own length limit and padding; a counter needs neither.
    tok.no_truncation()
    tok.no_padding()
    return tok


def load(tokenizer_id: str):
    """Load (and cache) a tokenizer, turning a failed download into TokenizerUnavailable."""
    spec = SUPPORTED[tokenizer_id]
    try:
        if spec["family"] == "tiktoken":
            return _tiktoken_encoding(spec["encoding"])
        return _hf_tokenizer(spec["model"])
    except (OSError, ValueError) as exc:  # requests' connection errors are OSErrors
        if isinstance(exc, ValueError) and "unknown encoding" in str(exc).lower():
            raise
        raise _unavailable(tokenizer_id) from exc


def tokenize(text: str, tokenizer_id: str) -> dict:
    """Return {tokens: [{id, text}], count} for one tokenizer."""
    if tokenizer_id not in SUPPORTED:
        raise ValueError(f"unknown tokenizer '{tokenizer_id}'")

    spec = SUPPORTED[tokenizer_id]

    if spec["family"] == "tiktoken":
        enc = load(tokenizer_id)
        # A pasted transcript is user text, even if it contains a chat delimiter.
        ids = enc.encode_ordinary(text)
        source, starts = enc.decode_with_offsets(ids)
        tokens = _source_tokens(source, ids, starts)
        return {"tokens": tokens, "count": len(tokens)}

    if spec["family"] == "hf":
        tok = load(tokenizer_id)
        encoded = tok.encode(text, add_special_tokens=False)
        if tokenizer_id != "bert":
            # Byte-level vocabularies can expose raw UTF-8 bytes or artificial
            # leading spaces. Use the original string for the display instead.
            tokens = _source_tokens(text, encoded.ids, [start for start, _ in encoded.offsets])
        else:
            # Preserve WordPiece's explicit continuation markers.
            tokens = [{"id": tid, "text": piece} for tid, piece in zip(encoded.ids, encoded.tokens)]
        return {"tokens": tokens, "count": len(tokens)}

    raise ValueError(f"unhandled tokenizer family for '{tokenizer_id}'")


def _source_tokens(source, ids, starts):
    """Show each character once, even when its bytes span several tokens.

    Repeated start offsets give the earlier pieces empty text. Keep every ID
    and let the last piece display the completed character.
    """
    return [{"id": tid, "text": source[start:end]}
            for tid, start, end in zip(ids, starts, starts[1:] + [len(source)])]
