"""Paired comparison of two methods from one result file: difference in quality retained with a 95%
bootstrap interval over the same examples.  python -m app.compare FILE bm25_medium query_sentence_medium
"""
import json
import random
import sys


def paired_difference(file_data, new, old, rounds=2000, seed=0):
    m = file_data["methods"]
    base, a, b = (m[k]["per_example_scores"] for k in ("original", new, old))
    rng = random.Random(seed)
    n = len(base)
    diffs = []
    for _ in range(rounds):
        idx = [rng.randrange(n) for _ in range(n)]
        denom = sum(base[i] for i in idx)
        if denom:
            diffs.append(100 * (sum(a[i] for i in idx) - sum(b[i] for i in idx)) / denom)
    diffs.sort()
    point = 100 * (sum(a) - sum(b)) / sum(base)
    return {
        "points": round(point, 2),
        "ci95": [round(diffs[int(0.025 * len(diffs))], 2), round(diffs[int(0.975 * len(diffs)) - 1], 2)],
        "saved_new": m[new]["tokens_saved_pct"], "saved_old": m[old]["tokens_saved_pct"],
    }


if __name__ == "__main__":
    data = json.load(open(sys.argv[1]))
    print(paired_difference(data, sys.argv[2], sys.argv[3]))
