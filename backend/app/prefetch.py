"""Download every tokenizer's vocabulary once, so token counting works offline afterwards.

Run while online: python -m app.prefetch [tokenizer ids...]
Only vocabulary files are fetched; no prompt text is sent anywhere.
"""
import sys

from . import tokenizers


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


def cli():
    sys.exit(main(sys.argv[1:]))


if __name__ == "__main__":
    cli()
