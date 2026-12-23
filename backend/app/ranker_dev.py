"""Tune sentence rankers on TRAINING data only (see app/ranker.py for the protocol).

Cheap proxy: after compression, does a correct answer still appear in the text? No answering model,
so many variants can be compared quickly. Finalists are judged on real answers elsewhere.

Run: python -m app.ranker_dev --stage 1
"""
import argparse
import json
import time
from functools import lru_cache

from . import benchmark, ranker

# Tuning reruns the same passages with different weights, so cache model scores here only.
ranker.relevance = lru_cache(maxsize=20000)(ranker.relevance)

DEV_SEED = 100
RATIOS = (0.4, 0.6)


def dev_examples(task, n):
    from datasets import load_dataset

    if task == "squad":
        data = load_dataset(benchmark.DATASETS[task], split="train").shuffle(seed=DEV_SEED).select(range(n))
        return [{"text": e["context"], "question": e["question"], "golds": e["answers"]["text"]} for e in data]
    data = load_dataset(benchmark.DATASETS[task], "distractor", split="train").shuffle(seed=DEV_SEED)
    out = []
    for e in data:
        if e["answer"].strip().lower() in ("yes", "no"):
            continue
        c = e["context"]
        text = "\n\n".join(f"{t}: {''.join(s).strip()}" for t, s in zip(c["title"], c["sentences"]))
        out.append({"text": text, "question": e["question"], "golds": [e["answer"]]})
        if len(out) == n:
            break
    return out


def survives(text, golds):
    hay = f" {benchmark.normalize_answer(text)} "
    return any(f" {benchmark.normalize_answer(g)} " in hay for g in golds)


def proxy(examples, compress):
    """(answer survival among examples where it was findable at all, share of words saved)."""
    kept = total = before = after = 0
    for ex in examples:
        out = compress(ex["text"], ex["question"])
        before += len(ex["text"].split())
        after += len(out.split())
        if survives(ex["text"], ex["golds"]):
            total += 1
            kept += survives(out, ex["golds"])
    return round(100 * kept / total, 2), round(100 * (1 - after / before), 2)


def compressor_for(spec, ratio):
    """Same selection as the product path, without building its diff (slow, not needed here)."""
    def run(text, query):
        units = ranker.sentence_units(text, [])
        if len(units) <= 1:
            return text
        if spec == "lexical":
            return ranker.kept_text([], units, ranker.lexical([u[2] for u in units], query), ratio)
        how = dict(spec)
        keep_above = how.pop("keep_above", None)
        return ranker.kept_text([], units, ranker.scores_for(units, query, **how), ratio, keep_above)

    return run


def evaluate(specs, tasks, ratios=RATIOS):
    rows = []
    for label, spec in specs.items():
        row = {"label": label}
        start = time.time()
        for task, examples in tasks.items():
            for ratio in ratios:
                row[f"{task}_{ratio}"] = proxy(examples, compressor_for(spec, ratio))
        row["seconds"] = round(time.time() - start, 1)
        row["mean_survival"] = round(sum(v[0] for k, v in row.items() if "_0." in k) / (len(tasks) * len(ratios)), 2)
        rows.append(row)
        print(json.dumps(row), flush=True)
    return rows


STAGES = {
    1: {"lexical": "lexical", **{k: {"key": k} for k in [*ranker.BI_MODELS, *ranker.CROSS_MODELS]}},
}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", type=int, default=1)
    ap.add_argument("--specs", default=None, help="JSON file of {label: spec}, instead of a stage")
    ap.add_argument("--squad", type=int, default=600)
    ap.add_argument("--hotpot", type=int, default=250)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    specs = json.load(open(args.specs)) if args.specs else STAGES[args.stage]
    tasks = {"squad": dev_examples("squad", args.squad), "hotpotqa": dev_examples("hotpotqa", args.hotpot)}
    rows = evaluate(specs, tasks)
    if args.out:
        json.dump(rows, open(args.out, "w"), indent=2)
