"""Toksnip and Headroom on the same eight LogHub samples: tokens left, and which problem lines survive.

Run it in a virtual environment of its own, outside this repository, with both released packages:
    pip install toksnip==0.3.0 headroom-ai==0.46.0
    python compare_headroom.py path/to/loghub frontend/src/headroomComparison.json
The folder holds the eight *_2k.log files from https://github.com/logpai/loghub (not committed here).

The check for lost lines is a plain word list, not Toksnip's own rule. A line's digits and ids are
masked, so the same message at two times counts once. Only the last 60 characters are compared, because
Headroom can move the start of a line into a heading. Headroom keeps what it leaves out on the computer
and prints a hash the model can use to fetch it: "missing" means not in the text the model is given first.
"""
import json
import os
import re
import sys
from datetime import date
from importlib.metadata import version
from pathlib import Path

os.environ.setdefault("HEADROOM_OFFLINE", "1")

from headroom import compress  # noqa: E402
from toksnip import logs, tokenizers  # noqa: E402

PROBLEM = re.compile(r"\b(errors?|fail(?:ed|ure)?|fatal|warn(?:ing)?|exception|denied|invalid|refused|timeout)\b", re.I)


def count(text):
    return tokenizers.tokenize(text, "gpt-4o")["count"]


def mask(line):
    return re.sub(r"\s+", " ", re.sub(r"[0-9a-fA-F]*\d[0-9a-fA-F]*", "#", line)).strip()


def problems(text):
    return {mask(line)[-60:] for line in text.split("\n") if PROBLEM.search(line)}


def headroom(text):
    messages = [
        {"role": "user", "content": "What failed in this log?"},
        {"role": "assistant", "content": None, "tool_calls": [
            {"id": "c1", "type": "function", "function": {"name": "read_log", "arguments": "{}"}}]},
        {"role": "tool", "tool_call_id": "c1", "content": text},
    ]
    return str(compress(messages, model="gpt-4o").messages[-1]["content"])


def main(folder, out):
    tools = {"toksnip": lambda text: logs.preview(text, "medium")["compressed"], "headroom": headroom}
    rows = []
    for file in sorted(Path(folder).glob("*_2k.log")):
        text = file.read_text(errors="replace").replace("\r\n", "\n")
        row = {"log": file.name.split("_")[0], "tokens": count(text), "problem_messages": len(problems(text))}
        for name, tool in tools.items():
            small = tool(text)
            left, masked = count(small), mask(small)
            row[name] = {"tokens": left, "saved_pct": round(100 * (1 - left / row["tokens"]), 1),
                         "problem_messages_missing": sum(p not in masked for p in problems(text))}
        rows.append(row)
    total = {"tokens": sum(r["tokens"] for r in rows), "problem_messages": sum(r["problem_messages"] for r in rows)}
    for name in tools:
        left = sum(r[name]["tokens"] for r in rows)
        total[name] = {"tokens": left, "saved_pct": round(100 * (1 - left / total["tokens"]), 1),
                       "problem_messages_missing": sum(r[name]["problem_messages_missing"] for r in rows)}
    result = {"date": date.today().isoformat(), "tokenizer": "o200k_base",
              "versions": {p: version(p) for p in ("toksnip", "headroom-ai")},
              "settings": "Toksnip log compaction at Medium. Headroom compress() defaults, base install, log as a tool result.",
              "rows": rows, "total": total}
    Path(out).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(total))


if __name__ == "__main__":
    main(*sys.argv[1:])
