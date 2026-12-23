"""Across-seed summary of benchmark result files (E3, E4): mean and range of quality retained.

Reads the `<task>_n<N>_seed<S>_<model>_subset-...json` files for one task, n and model and prints a
markdown table. Every number comes from a file in backend/results/, so the tables in context.md and
docs/evidence.md can be regenerated: `python -m app.aggregate_seeds squad 500`.
"""
import glob
import json
import os
import statistics
import sys

RESULTS = os.path.join(os.path.dirname(os.path.dirname(__file__)), "results")


def load(task, n, model_hint=None, subset_hint=None):
    files = sorted(glob.glob(os.path.join(RESULTS, f"{task}_n{n}_seed*_*.json")))
    if model_hint:
        files = [f for f in files if model_hint in os.path.basename(f)]
    if subset_hint:
        files = [f for f in files if subset_hint in os.path.basename(f)]
    runs = {}
    for f in files:
        d = json.load(open(f))
        runs[d["meta"]["seed"]] = (os.path.basename(f), d)
    return runs


def summarise(runs):
    seeds = sorted(runs)
    names = [k for k in runs[seeds[0]][1]["methods"] if k != "original"]
    rows = []
    for name in names:
        ret = [runs[s][1]["methods"][name]["quality_retained"] for s in seeds]
        saved = [runs[s][1]["methods"][name]["tokens_saved_pct"] for s in seeds]
        lo = [runs[s][1]["methods"][name]["quality_retained_ci95"] or [None, None] for s in seeds]
        rows.append({
            "method": name, "saved_mean": statistics.mean(saved), "retained_mean": statistics.mean(ret),
            "retained_min": min(ret), "retained_max": max(ret), "per_seed": ret,
            "ci_lo_min": min(c[0] for c in lo if c[0] is not None), "ci_hi_max": max(c[1] for c in lo if c[1] is not None),
        })
    return seeds, rows


def markdown(seeds, rows, runs):
    base = [round(runs[s][1]["methods"]["original"]["score"], 3) for s in seeds]
    head = f"Seeds {seeds}; uncompressed baseline score per seed {base}; n={runs[seeds[0]][1]['meta']['n']}.\n\n"
    out = [head, "| Method | Saved % (mean) | Retained (mean) | Range over seeds | Widest 95% CI |", "|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['method']} | {r['saved_mean']:.1f} | {100 * r['retained_mean']:.1f}% | "
                   f"{100 * r['retained_min']:.1f}-{100 * r['retained_max']:.1f}% | "
                   f"{100 * r['ci_lo_min']:.0f}-{100 * r['ci_hi_max']:.0f}% |")
    return "\n".join(out)


if __name__ == "__main__":
    task, n = sys.argv[1], int(sys.argv[2])
    model = sys.argv[3] if len(sys.argv) > 3 else None
    runs = load(task, n, model)
    seeds, rows = summarise(runs)
    print(markdown(seeds, rows, runs))
    print("\nFiles:", *[runs[s][0] for s in seeds], sep="\n  ")
