"""Download every tokenizer's vocabulary once, so token counting works offline afterwards.

Run while online:
    python -m app.prefetch [tokenizer ids...]          fill the usual caches on this computer
    python -m app.prefetch --bundle [tokenizer ids...] write the files into app/vocab, so a package or
                                                       image built from this folder works offline
Only vocabulary files are fetched; no prompt text is sent anywhere.
"""
import os
import shutil
import sys
from pathlib import Path

from . import tokenizers

# Bundled by default: the counters the website, API and MCP use unless asked otherwise. Together
# about 8 MB on disk. o200k_harmony reuses the o200k_base file.
BUNDLE_DEFAULT = ("gpt-4o", "gpt-3.5-4", "openai-harmony", "llama")


def main(ids=None):
    failed = []
    for tokenizer_id in ids or tokenizers.SUPPORTED:
        try:
            tokenizers.tokenize("Toksnip", tokenizer_id)
            print(f"ok      {tokenizer_id}")
        except tokenizers.TokenizerUnavailable:
            print(f"failed  {tokenizer_id}")
            failed.append(tokenizer_id)
    return 1 if failed else 0


def bundle(ids=None, dest=None):
    """Write vocabulary files for `ids` into dest (default app/vocab). Returns the files written."""
    import tiktoken
    import tiktoken.registry
    from transformers import AutoTokenizer

    dest = Path(dest) if dest else tokenizers.BUNDLED_VOCAB
    if tiktoken.registry.ENCODING_CONSTRUCTORS is None:
        tiktoken.registry._find_constructors()
    written = []
    for tokenizer_id in ids or BUNDLE_DEFAULT:
        spec = tokenizers.SUPPORTED[tokenizer_id]
        if spec["family"] == "tiktoken":
            target = dest / "tiktoken"
            target.mkdir(parents=True, exist_ok=True)
            previous = os.environ.get("TIKTOKEN_CACHE_DIR")
            os.environ["TIKTOKEN_CACHE_DIR"] = str(target)
            try:
                tiktoken.Encoding(**tiktoken.registry.ENCODING_CONSTRUCTORS[spec["encoding"]]())
            finally:
                if previous is None:
                    os.environ.pop("TIKTOKEN_CACHE_DIR", None)
                else:
                    os.environ["TIKTOKEN_CACHE_DIR"] = previous
            written.extend(sorted(str(p) for p in target.iterdir() if not p.name.endswith(".tmp")))
        else:
            target = dest / "hf" / spec["model"].replace("/", "--")
            if target.exists():
                shutil.rmtree(target)
            AutoTokenizer.from_pretrained(spec["model"]).save_pretrained(str(target))
            written.extend(sorted(str(p) for p in target.iterdir()))
        print(f"bundled {tokenizer_id}")
    return sorted(set(written))


def cli():
    args = sys.argv[1:]
    if args[:1] == ["--bundle"]:
        bundle(args[1:] or None)
        sys.exit(0)
    sys.exit(main(args))


if __name__ == "__main__":
    cli()
