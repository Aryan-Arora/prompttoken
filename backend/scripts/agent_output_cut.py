# /// script
# requires-python = ">=3.10"
# dependencies = ["toksnip==0.3.0", "tiktoken"]
# ///
"""What Codex passes to the model when a command prints a whole log: the start and the end.

    uv run backend/scripts/agent_output_cut.py frontend/src/agentOutputCut.json

Uses the eight public logs and the problem-line rule of frontend/public/check-savings.py. The cut follows
openai/codex at CODEX: 10,000 tokens per command and 12,000 per MCP reply, at four bytes a token, half from
each end. It is a copy of that rule, not a run of Codex. An agent can also search a log instead of printing it.
"""
import importlib.util
import json
import sys
import urllib.request
from datetime import date
from pathlib import Path

CODEX = "cfbdbdcc4a6308425c91e70d30fca332f1bdd530"
SHELL_BYTES, MCP_BYTES = 40_000, 48_000

spec = importlib.util.spec_from_file_location(
    "check_savings", Path(__file__).parents[2] / "frontend/public/check-savings.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


def cut(text, limit):
    raw = text.encode()
    if len(raw) <= limit:
        return text
    half = limit // 2
    return raw[:half].decode(errors="ignore") + "\n" + raw[-half:].decode(errors="ignore")


def main(out):
    rows = []
    for name in check.LOGS:
        with urllib.request.urlopen(check.SOURCE.format(name), timeout=60) as reply:
            text = reply.read().decode("utf-8", "replace").replace("\r\n", "\n")
        found = check.problems(text)

        def kept(shown):
            return len(found & {check.mask(line) for line in shown.split("\n")})

        printed, short = cut(text, SHELL_BYTES), check.shorten(text)
        reply = cut(short, MCP_BYTES)
        rows.append({
            "log": name, "tokens": check.count(text), "problems": len(found),
            "printed": {"tokens": check.count(printed), "problems": kept(printed)},
            "toksnip": {"tokens": check.count(short), "problems": kept(short), "cut": reply != short},
            "toksnipInCodex": {"tokens": check.count(reply), "problems": kept(reply)},
        })
        print(rows[-1])
    total = {"tokens": sum(r["tokens"] for r in rows), "problems": sum(r["problems"] for r in rows)}
    for key in ("printed", "toksnip", "toksnipInCodex"):
        total[key] = {field: sum(r[key][field] for r in rows) for field in ("tokens", "problems")}
    print(total)
    result = {"date": date.today().isoformat(), "codex": CODEX, "tokenizer": "o200k_base", "toksnip": "0.3.0",
              "rows": rows, "total": total}
    Path(out).write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
