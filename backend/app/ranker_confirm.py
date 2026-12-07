"""Second, larger test of rank_small. Written and committed BEFORE it was run.

Why: the first test (seeds 5 and 6, 500 questions each) FAILED the pass mark in app/ranker.py.
rank_small beat query_sentence by 2.5 and 3.5 points on seed 5 but by 1.6 and 1.4 on seed 6, with
intervals touching zero. That result stands and is reported with this one.

Data: validation questions that no run with seeds 0 to 6 ever drew. SQuAD n=2000, HotpotQA n=1000.
Only rank_small is tested (rank_best did worse and is dropped), so there is one candidate.
Pass (same bar as before): on SQuAD, at medium or aggressive, at least 2 points more quality
retained than query_sentence, paired 95% interval above zero, no more than 1.5 points fewer tokens
saved; and no more than 2 points worse on HotpotQA at that level.
Second answering model (reported, not part of the pass): HotpotQA n=300 answered by
Qwen2.5-1.5B-Instruct, to see whether the gain holds with a model that writes its answer.

Run: python -m app.ranker_confirm
"""
import json
import random

from . import benchmark, compare

LEVELS = ("medium", "aggressive")
METHODS = [f"{m}_{lvl}" for m in ("query_sentence", "rank_small") for lvl in LEVELS]
USED_SEEDS = range(7)
_load = benchmark.load_examples


def unused_examples(task, n, seed):
    used = {e["question"] for s in USED_SEEDS for e in _load(task, 500, s)}
    pool_size = 10000 if task == "squad" else 5000
    pool = [e for e in _load(task, pool_size, 0) if e["question"] not in used]
    random.Random(seed).shuffle(pool)
    return pool[:n]


def run(task, n, model=None, tag=""):
    benchmark.load_examples = unused_examples
    out = benchmark.RESULTS_DIR / f"{task}_n{n}_unused_subset-confirm{tag}.json"
    result, path = benchmark.run(task, n=n, seed=77, model=model, only=METHODS, out=out)
    for lvl in LEVELS:
        a, b = result["methods"][f"rank_small_{lvl}"], result["methods"][f"query_sentence_{lvl}"]
        diff = compare.paired_difference(result, f"rank_small_{lvl}", f"query_sentence_{lvl}")
        print(json.dumps({"task": task + tag, "n": result["meta"]["n"], "level": lvl,
                          "query_sentence": b["quality_retained"], "rank_small": a["quality_retained"],
                          **diff}), flush=True)
    print("Saved", path, flush=True)


if __name__ == "__main__":
    run("squad", 2000)
    run("hotpotqa", 1000)
    run("hotpotqa", 300, model="Qwen/Qwen2.5-1.5B-Instruct", tag="-qwen15b")
