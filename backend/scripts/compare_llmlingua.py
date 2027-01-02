# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["toksnip==0.3.0", "tiktoken", "llmlingua==0.2.2", "torch"]
# ///
"""LLMLingua-2 and Toksnip on the same eight public logs, cut to the same size.

    uv run backend/scripts/compare_llmlingua.py frontend/src/llmlinguaComparison.json [planted cases per log and kind]

LLMLingua-2 is the small published model, kept to the share of tokens that Toksnip kept on that text. It
runs as its README shows, with line breaks forced. About 15 minutes on four CPU cores.
Logs are outside what it was trained on (meeting transcripts). The logs and the planted cases were used
while building Toksnip. No model is asked about either version.
"""
import json
import multiprocessing
import random
import re
import sys
import urllib.request
from datetime import date
from importlib.metadata import version
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from compare_log_cuts import cases, check, logs  # noqa: E402

from llmlingua import PromptCompressor  # noqa: E402

MODEL = "microsoft/llmlingua-2-bert-base-multilingual-cased-meetingbank"


def squeeze(text):
    return re.sub(r"\s+", "", text)


def answered(text, kind, answer):
    """Is the planted answer still readable? Lenient: spaces and punctuation may be gone."""
    if kind in ("nearby", "distant"):  # a short number, so it must be on the line about the pool
        return any("pool" in line.lower() and re.search(rf"(?<!\d){answer}(?!\d)", line) for line in text.split("\n"))
    letters = lambda value: re.sub(r"[\W_]+", "", value)  # noqa: E731
    return any(letters(answer) in letters(line) for line in text.split("\n"))


def one(job):
    """Everything for one log: [row for the whole log, answers kept by kind, tokens by tool]."""
    name, trials = job
    import torch
    torch.set_num_threads(1)
    compressor = PromptCompressor(MODEL, use_llmlingua2=True, device_map="cpu")

    def lingua(text, rate):
        return compressor.compress_prompt(text, rate=rate, force_tokens=["\n"])["compressed_prompt"]

    with urllib.request.urlopen(check.SOURCE.format(name), timeout=60) as reply:
        text = reply.read().decode("utf-8", "replace").replace("\r\n", "\n")
    full, short = check.count(text), check.shorten(text)
    other = lingua(text, check.count(short) / full)

    # LLMLingua puts spaces around punctuation, so spaces are ignored when looking for a line or an answer.
    forms = {}
    for line in text.split("\n"):
        if check.PROBLEM.search(line):
            forms.setdefault(check.mask(line), set()).add(check.mask(squeeze(line)))

    def intact(result):
        left = {check.mask(squeeze(line)) for line in result.split("\n")}
        return sum(bool(form & left) for form in forms.values())

    row = {"log": name, "tokens": full, "problems": len(forms),
           "toksnip": {"tokens": check.count(short), "problems": intact(short)},
           "llmlingua": {"tokens": check.count(other), "problems": intact(other)}}
    kept, size = {}, {}
    lines = [line for line in text.split("\n") if line.strip()]
    for kind in cases.KINDS:
        for trial in range(trials):
            window, _, answer = cases.make_case(lines, kind, random.Random(f"0-{name}-{kind}-{trial}"))
            mine = logs.compact(window, "medium")
            rate = check.count(mine) / check.count(window)
            versions = {"full": window, "toksnip": mine, "llmlingua": lingua(window, rate)}
            for tool, result in versions.items():
                size[tool] = size.get(tool, 0) + check.count(result)
                counts = kept.setdefault(tool, dict.fromkeys(cases.KINDS, 0))
                counts[kind] += answered(result, kind, answer)
    print(row, kept, size, flush=True)
    return row, kept, size


def main(out, trials=3):
    with multiprocessing.get_context("spawn").Pool(4) as pool:
        parts = pool.map(one, [(name, trials) for name in check.LOGS], chunksize=1)
    rows = [row for row, _, _ in parts]
    tools = list(parts[0][2])
    size = {tool: sum(part[2][tool] for part in parts) for tool in tools}
    kept = {tool: {kind: sum(part[1][tool][kind] for part in parts) for kind in cases.KINDS} for tool in tools}
    total = {key: sum(row[key] for row in rows) for key in ("tokens", "problems")}
    for tool in ("toksnip", "llmlingua"):
        total[tool] = {key: sum(row[tool][key] for row in rows) for key in ("tokens", "problems")}
    result = {"date": date.today().isoformat(), "tokenizer": "o200k_base", "model": MODEL,
              "versions": {"toksnip": "0.3.0", "llmlingua": version("llmlingua")}, "rows": rows, "total": total,
              "planted": {"perKind": trials * len(check.LOGS), "tokens": size, "kept": kept}}
    print(json.dumps({"total": total, "planted": result["planted"]}, indent=1))
    Path(out).write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main(sys.argv[1], *map(int, sys.argv[2:]))
