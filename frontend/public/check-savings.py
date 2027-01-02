# /// script
# requires-python = ">=3.10"
# dependencies = ["toksnip==0.3.0", "tiktoken"]
# ///
"""Check Toksnip's savings yourself. Everything runs on your computer; no text is sent to Toksnip.

Repeat our log test (downloads eight public logs from GitHub, about 2 MB):
    uv run https://toksnip.com/check-savings.py

Measure your own file, and save the shorter copy next to it:
    uv run https://toksnip.com/check-savings.py app.log
    uv run https://toksnip.com/check-savings.py report.txt --question "When does the contract end?"

Tokens are counted here with OpenAI's tiktoken (o200k_base), not taken from Toksnip's own report.
Problem lines are found with a plain word list, not Toksnip's rule. Claude and Gemini count
differently. Fewer tokens does not prove equal answers: ask your model the same question with both files.
"""
import argparse
import os
import re
import sys
import urllib.request
from pathlib import Path

os.environ.setdefault("TRANSFORMERS_NO_ADVISORY_WARNINGS", "1")  # a notice about models this does not use

from toksnip import logs, services  # first, so tiktoken can use the word list shipped with it
import tiktoken

LOGS = ["Apache", "BGL", "HDFS", "Linux", "OpenSSH", "OpenStack", "Spark", "Zookeeper"]
SOURCE = "https://raw.githubusercontent.com/logpai/loghub/dd61d0952749ee7963bde24220d1be5ede023033/{0}/{0}_2k.log"
PROBLEM = re.compile(r"\b(errors?|fail(?:ed|ure)?|fatal|warn(?:ing)?|exception|denied|invalid|refused|timeout)\b", re.I)


def count(text):
    return len(tiktoken.get_encoding("o200k_base").encode(text, disallowed_special=()))


def mask(line):
    """The same message at two times, or with two ids, counts once."""
    return re.sub(r"\s+", " ", re.sub(r"[0-9a-fA-F]*\d[0-9a-fA-F]*", "#", line)).strip()


def problems(text):
    return {mask(line) for line in text.split("\n") if PROBLEM.search(line)}


def shorten(text, question=""):
    is_log = not question and (logs.looks_like_log(text) or logs.looks_like_tool_output(text))
    return services.compress_prompt(text, tokenizer_ids=[], method="logs" if is_log else "auto",
                                    level="medium", query=question, max_characters=2_000_000)["compressed"]


def row(name, text, short):
    before, after, found = count(text), count(short), problems(text)
    kept = len(found & {mask(line) for line in short.split("\n")})
    print(f"{name:<12}{before:>10,}{after:>10,}{100 * (1 - after / before):>8.1f}%"
          f"{f'{kept} of {len(found)}' if found else 'none found':>16}")
    return before, after, kept, len(found)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file", nargs="?", type=Path, help="a text or log file (default: repeat our log test)")
    parser.add_argument("--question", default="", help="what you want to know from the document")
    args = parser.parse_args()
    head = f"{'':<12}{'before':>10}{'after':>10}{'saved':>9}{'problems kept':>16}"

    if args.file:
        text = args.file.read_text(encoding="utf-8", errors="replace")
        if not text.strip():
            sys.exit(f"{args.file} has no text.")
        short = shorten(text, args.question)
        copy = args.file.with_name(args.file.stem + ".short" + args.file.suffix)
        if copy.exists():
            sys.exit(f"{copy} already exists. Move it, then run this again.")
        copy.write_text(short, encoding="utf-8")
        print(head)
        row("your file", text, short)
        print(f"\nShorter copy: {copy}\nAsk your model the same question with each file and compare the answers.")
        return

    print(head)
    rows = []
    for name in LOGS:
        with urllib.request.urlopen(SOURCE.format(name), timeout=60) as reply:
            text = reply.read().decode("utf-8", "replace").replace("\r\n", "\n")
        rows.append(row(name, text, shorten(text)))
    before, after, kept, found = map(sum, zip(*rows))
    print(f"{'Total':<12}{before:>10,}{after:>10,}{100 * (1 - after / before):>8.1f}%{f'{kept} of {found}':>16}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, services.ServiceInputError) as problem:
        sys.exit(f"Stopped: {problem}")
