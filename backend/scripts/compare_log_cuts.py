# /// script
# requires-python = ">=3.11"
# dependencies = ["toksnip==0.3.0", "tiktoken"]
# ///
"""tail, grep and Toksnip on the same eight public logs: tokens, problem lines, and whether the cause survives.

    uv run backend/scripts/compare_log_cuts.py frontend/src/logCuts.json

Part 1 cuts whole 2,000-line logs. Part 2 plants one problem in 100-line windows, using the cases of
backend/app/logs_debug.py, and checks that the value which answers the question is still in the text.
No model is asked. grep looks for the same words that define a problem line in
frontend/public/check-savings.py, so it cannot lose one: only part 2 can show what grep misses.
The logs were used while building Toksnip, and the planted cases were written for it.
"""
import importlib.util
import json
import random
import sys
import types
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TAIL, CONTEXT, TRIALS = 200, 3, 25


def load(name, path, package=""):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    module.__package__ = package
    spec.loader.exec_module(module)
    return module


check = load("check_savings", ROOT / "frontend/public/check-savings.py")

from toksnip import logs  # noqa: E402

# logs_debug.py imports the benchmark runner for its model half, which is not used here.
package = types.ModuleType("cases")
package.benchmark, package.logs, package.tokenizers = None, logs, None
sys.modules["cases"] = package
cases = load("cases.logs_debug", ROOT / "backend/app/logs_debug.py", "cases")


def grep(text, context):
    """grep -iwE -C <context>, without the -- lines between groups."""
    lines = text.split("\n")
    keep = {j for i, line in enumerate(lines) if check.PROBLEM.search(line)
            for j in range(max(0, i - context), min(len(lines), i + context + 1))}
    return "\n".join(lines[i] for i in sorted(keep))


def tail(text, count):
    return "\n".join(text.rstrip("\n").split("\n")[-count:])


def main(out):
    texts = {}
    for name in check.LOGS:
        with urllib.request.urlopen(check.SOURCE.format(name), timeout=60) as reply:
            texts[name] = reply.read().decode("utf-8", "replace").replace("\r\n", "\n")

    whole = {"tail": lambda t: tail(t, TAIL), "grep": lambda t: grep(t, 0),
             "grepContext": lambda t: grep(t, CONTEXT), "toksnip": check.shorten}
    rows = []
    for name, text in texts.items():
        found = check.problems(text)
        row = {"log": name, "tokens": check.count(text), "problems": len(found)}
        for tool, cut in whole.items():
            short = cut(text)
            row[tool] = {"tokens": check.count(short),
                         "problems": len(found & {check.mask(line) for line in short.split("\n")})}
        rows.append(row)
        print(row)
    total = {key: sum(row[key] for row in rows) for key in ("tokens", "problems")}
    for tool in whole:
        total[tool] = {key: sum(row[tool][key] for row in rows) for key in ("tokens", "problems")}

    # Same size as Toksnip's version, so tail is not simply given less room.
    planted = {"tail": lambda t: cases._cut(t, len(logs.compact(t, "medium"))), "grep": whole["grep"],
               "grepContext": whole["grepContext"], "toksnip": lambda t: logs.compact(t, "medium")}
    kept = {tool: {kind: 0 for kind in cases.KINDS} for tool in planted}
    size = dict.fromkeys(["full", *planted], 0)
    for name, text in texts.items():
        lines = [line for line in text.split("\n") if line.strip()]
        for kind in cases.KINDS:
            for trial in range(TRIALS):
                window, _, answer = cases.make_case(lines, kind, random.Random(f"0-{name}-{kind}-{trial}"))
                size["full"] += check.count(window)
                for tool, cut in planted.items():
                    short = cut(window)
                    size[tool] += check.count(short)
                    kept[tool][kind] += cases.found(short, answer)
    result = {"date": date.today().isoformat(), "tokenizer": "o200k_base", "toksnip": "0.3.0",
              "tailLines": TAIL, "grepContextLines": CONTEXT, "rows": rows, "total": total,
              "planted": {"perKind": TRIALS * len(texts), "tokens": size, "kept": kept}}
    print(json.dumps({"total": total, "planted": result["planted"]}, indent=1))
    Path(out).write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
