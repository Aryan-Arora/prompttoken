"""Do unusual numbers survive log compaction? (proxy check, no answer model)

Real LogHub windows get 25 look-alike routine lines planted, identical except for their values, and
one of them carries the clue:
  spike  one duration_ms is 300-1000 times the others
  rare   one status is 503 among status=200
The check is whether that exact line is still in the output. Unlike the "outlier" kind in
app/logs_debug.py, the clue line has nothing else unique about it, so only the number can save it.
Pass mark: in app/logs.py.
Run: python -m app.logs_outliers [--old path/to/logs.py]
"""
import argparse
import importlib.util
import json
import random
import sys
from pathlib import Path

from . import logs, logs_debug

ROOT = Path(__file__).resolve().parent.parent


def make_case(lines, kind, rng):
    start = rng.randrange(0, len(lines) - logs_debug.WINDOW)
    window = lines[start:start + logs_debug.WINDOW]
    spots = sorted(rng.sample(range(len(window)), 25))
    odd = spots[rng.randrange(5, 20)]
    clue = None
    for offset, spot in enumerate(spots):
        took, status = rng.randint(20, 90), 200
        if spot == odd:
            took = took * rng.randint(300, 1000) if kind == "spike" else took
            status = 503 if kind == "rare" else 200
        line = f"{logs_debug._prefix(window[min(spot + offset, len(window) - 1)])} INFO served request " \
               f"path=/api/items status={status} duration_ms={took}"
        window.insert(spot + offset, line)
        if spot == odd:
            clue = line
    return "\n".join(window), clue


def run(module, trials=25, seed=0):
    out = {}
    files = sorted((ROOT / "data" / "loghub").glob("*_2k.log"))
    for kind in ("spike", "rare"):
        for level in ("light", "medium", "aggressive"):
            kept = total = 0
            for f in files:
                lines = [x for x in f.read_text(errors="replace").replace("\r\n", "\n").split("\n") if x.strip()]
                for trial in range(trials):
                    rng = random.Random(f"{seed}-{f.name}-{kind}-{trial}")
                    text, clue = make_case(lines, kind, rng)
                    kept += clue in module.compact(text, level).split("\n")
                    total += 1
            out[f"{kind}/{level}"] = round(100 * kept / total, 1)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--old")
    args = ap.parse_args()
    module = logs
    if args.old:
        spec = importlib.util.spec_from_file_location("app.logs_old", args.old)
        module = importlib.util.module_from_spec(spec)
        sys.modules["app.logs_old"] = module
        spec.loader.exec_module(module)
    print(json.dumps(run(module), indent=2))
