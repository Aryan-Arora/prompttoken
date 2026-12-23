"""Measure log compaction on public log samples (LogHub, research/academic licence; not committed).

Get the *_2k.log samples from https://github.com/logpai/loghub into data/loghub, then:
    python -m app.logs_eval
The pass mark is in app/logs.py. "kinds kept" is a check that does not use the compactor's own idea of
what matters: every line is reduced to its wording (all digits masked), and we count how many of
those wordings still appear.
"""
import json
import re
import time
from datetime import date
from pathlib import Path

from . import logs, tokenizers

ROOT = Path(__file__).resolve().parent.parent


def wording(line):
    return re.sub(r"[0-9a-f]*\d[0-9a-f]*", "#", logs.message_key(line))


def measure(text):
    count = lambda t: tokenizers.tokenize(t, "gpt-4o")["count"]
    before, kinds = count(text), {wording(x) for x in text.split("\n") if x.strip()}
    out = {"lines": len(text.rstrip("\n").split("\n")), "tokens": before, "levels": {}}
    for level in logs.LEVELS:
        start = time.perf_counter()
        small = logs.preview(text, level)["compressed"]
        kept = {wording(x) for x in small.split("\n") if x.strip()}
        out["levels"][level] = {
            "tokens_saved_pct": round(100 * (1 - count(small) / before), 1),
            "warning_error_messages_lost": len(logs.missing_messages(text, small)),
            "line_kinds_kept_pct": round(100 * len(kinds & kept) / len(kinds), 1),
            "seconds": round(time.perf_counter() - start, 2),
        }
    return out


def main():
    files = sorted((ROOT / "data" / "loghub").glob("*_2k.log"))
    sets = {f.name.split("_")[0]: measure(f.read_text(errors="replace").replace("\r\n", "\n")) for f in files}
    passed = sum(s["levels"]["medium"]["tokens_saved_pct"] >= 30 for s in sets.values())
    light_passed = sum(s["levels"]["light"]["tokens_saved_pct"] >= 5 for s in sets.values())
    result = {
        "meta": {"experiment": "log compaction on LogHub 2k samples", "date": date.today().isoformat(),
                 "sets": len(sets), "sets_saving_30pct_at_medium": passed,
                 "sets_saving_5pct_at_light": light_passed,
                 "messages_lost_total": sum(v["warning_error_messages_lost"]
                                            for s in sets.values() for v in s["levels"].values())},
        "sets": sets,
    }
    (ROOT / "results" / "logs_loghub_2k.json").write_text(json.dumps(result, indent=2))
    for name, s in sets.items():
        print(f"{name:10} " + "  ".join(
            f"{lvl}: {v['tokens_saved_pct']:>5}% saved, {v['line_kinds_kept_pct']:>5}% kinds, lost {v['warning_error_messages_lost']}"
            for lvl, v in s["levels"].items()))
    print(json.dumps(result["meta"]))


if __name__ == "__main__":
    main()
