"""Re-measure Auto on the code test set (tests/fixtures/code). Prints tokens saved (o200k) per file
and level, the route taken, and what was shrunk.

    cd backend && python scripts/code_bench.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import services  # noqa: E402

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "code"
LEVELS = ("light", "medium", "aggressive")


def main():
    print(f"{'file':24} {'route':6} " + " ".join(f"{lv:>10}" for lv in LEVELS) + "  shrunk (medium)")
    for path in sorted(FIXTURES.glob("*.txt")):
        text = path.read_text()
        cells, route, shrunk = [], "", {}
        for level in LEVELS:
            out = services.compress_prompt(text, method="auto", level=level, tokenizer_ids=["gpt-4o"])
            t = out["tokens"]["gpt-4o"]
            cells.append(f"{t['saved_pct']:>9.1f}%")
            if level == "medium":
                route, shrunk = out["auto"]["route"], out["auto"].get("code_shrunk", {})
        note = ", ".join(f"{k}={v}" for k, v in shrunk.items() if v)
        print(f"{path.stem:24} {route:6} " + " ".join(cells) + f"  {note}")


if __name__ == "__main__":
    main()
