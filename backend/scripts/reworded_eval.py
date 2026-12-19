"""Reworded questions: how often the question route keeps the answer (docs/evidence.md, 6i).

SQuAD v1.1 validation, shuffled with --seed. Each example is split by the share of the question's
words found in the answer's sentence: under 0.34 counts as "reworded". Measures whether any gold
answer string survives compression (no answering model) and tokens saved (o200k).

    cd backend && python scripts/reworded_eval.py --n 1500 --seed 1
Seed 0 was used for tuning; seeds 1 and 2 are the test.
"""
import argparse
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import tiktoken  # noqa: E402
from datasets import load_dataset  # noqa: E402

from app import compressor, lm_pruner  # noqa: E402

REWORDED = 0.34


def overlap(question, context, answer_start):
    for start, end, sentence in compressor.sentence_units(context):
        if start <= answer_start < end:
            q = set(lm_pruner._terms(question))
            return len(q & set(lm_pruner._terms(sentence))) / max(1, len(q))
    return 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1500)
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()
    enc = tiktoken.get_encoding("o200k_base")
    data = load_dataset("rajpurkar/squad", split="validation").shuffle(seed=args.seed).select(range(args.n))
    for level in ("medium", "aggressive"):
        for name, careful in (("before", False), ("after", True)):
            rows = []
            for ex in data:
                ctx, q = ex["context"], ex["question"]
                out = lm_pruner.select_sentences(ctx, q, level, careful=careful)["compressed"]
                rows.append((overlap(q, ctx, ex["answers"]["answer_start"][0]),
                             any(a in out for a in ex["answers"]["text"]),
                             1 - len(enc.encode(out)) / len(enc.encode(ctx))))

            def cell(rs):
                return (f"{100 * sum(r[1] for r in rs) / max(1, len(rs)):5.1f}% kept, "
                        f"{100 * statistics.mean(r[2] for r in rs):4.1f}% saved (n={len(rs)})")
            low = [r for r in rows if r[0] < REWORDED]
            high = [r for r in rows if r[0] >= REWORDED]
            print(f"{name:6} {level:10} all {cell(rows)} | reworded {cell(low)} | matching {cell(high)}")


if __name__ == "__main__":
    main()
