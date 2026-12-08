"""E8: how much does compression change answer quality as a human-rated dataset sees it?

Data: a seed-0 slice of nvidia/HelpSteer (CC-BY-4.0). Each row is a prompt, a response, and human
ratings from 0 to 4 for helpfulness, correctness, coherence, complexity and verbosity.

There are no human ratings of answers to *compressed* prompts, so this experiment uses an AI judge
and checks the judge against the humans first:

  1. Calibration. The judge rates the human-rated responses to the original prompts. Its agreement
     with the human helpfulness rating (Spearman rank correlation, bootstrap interval) is reported.
     If the correlation is under 0.3 the whole experiment is marked inconclusive: a judge that
     cannot reproduce human ratings of the original responses cannot be trusted on compressed ones.
  2. Compression. For the first N prompts, compress the whole prompt with each method.
  3. Answering. A small model answers each (original or compressed) prompt.
  4. Judging. The judge rates every answer against the ORIGINAL prompt, so a compressed prompt
     that changes the request is penalised. Judge score retained = mean judge score / the
     uncompressed answer's mean, with a paired bootstrap interval.

Limits stated in the output: judge scores are not human ratings; the answerer and judge are small
models; no human saw the compressed outputs (that is checklist T7).

Run: python -m app.quality_judge --n 100 --seed 0
"""
import argparse
import json
import math
import os
import random
import time
from datetime import date
from functools import lru_cache

from . import benchmark, methods as methods_mod, tokenizers

DATA = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "helpsteer_slice_n300_seed0.json")
RESULTS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "results")
ANSWER_MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
JUDGE_MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
METHODS = ["rule_based"] + [f"{m}_{lvl}" for m in ("lm_safe", "lm", "random_drop", "router") for lvl in ("medium", "aggressive")]
MIN_CORRELATION = 0.3

JUDGE_SYSTEM = (
    "You grade an assistant's reply to a user request. Reply with a single digit from 0 to 4: "
    "0 = unhelpful or wrong, 1 = poor, 2 = partly helpful, 3 = helpful, 4 = very helpful, correct and complete."
)


def ensure_slice(n=300, seed=0):
    if os.path.exists(DATA):
        return
    from datasets import load_dataset

    rows = list(load_dataset("nvidia/HelpSteer", split="train"))
    random.Random(seed).shuffle(rows)
    os.makedirs(os.path.dirname(DATA), exist_ok=True)
    with open(DATA, "w") as f:
        json.dump(rows[:n], f)


def load_slice():
    ensure_slice()
    with open(DATA) as f:
        return json.load(f)


def spearman(a, b):
    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2 + 1
            i = j + 1
        return r

    ra, rb = ranks(a), ranks(b)
    ma, mb = sum(ra) / len(ra), sum(rb) / len(rb)
    cov = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    va = math.sqrt(sum((x - ma) ** 2 for x in ra))
    vb = math.sqrt(sum((y - mb) ** 2 for y in rb))
    return cov / (va * vb) if va and vb else 0.0


def bootstrap_corr(a, b, seed, rounds=1000):
    rng = random.Random(seed)
    n, vals = len(a), []
    for _ in range(rounds):
        idx = [rng.randrange(n) for _ in range(n)]
        vals.append(spearman([a[i] for i in idx], [b[i] for i in idx]))
    vals.sort()
    return [round(vals[int(0.025 * rounds)], 3), round(vals[int(0.975 * rounds) - 1], 3)]


def judge_prompt(request, reply):
    return [
        {"role": "system", "content": JUDGE_SYSTEM},
        {"role": "user", "content": f"User request:\n{request}\n\nAssistant reply:\n{reply}\n\nScore (0-4):"},
    ]


@lru_cache(maxsize=1)
def _load_model(model_name):
    """One copy of the weights, shared by the judge and the answerer (two copies exhaust 16 GB)."""
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    device = "mps" if torch.backends.mps.is_available() else "cpu"
    dtype = torch.bfloat16 if device == "mps" else torch.float32
    tok = AutoTokenizer.from_pretrained(model_name, padding_side="left")
    model = AutoModelForCausalLM.from_pretrained(model_name, dtype=dtype).to(device).eval()
    return tok, model, device


def _batches(texts, batch_size):
    """Indices grouped by similar length, so padding stays small."""
    order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
    for lo in range(0, len(order), batch_size):
        yield min(lo + batch_size, len(order)), order[lo:lo + batch_size]


def _release(device):
    """Return cached GPU memory; without this MPS keeps growing with every new sequence length."""
    if device == "mps":
        import torch

        torch.mps.empty_cache()


def make_judge(model_name=JUDGE_MODEL, batch_size=4):
    """Returns judge(pairs) -> expected score in [0, 4] for each (request, reply)."""
    import torch

    tok, model, device = _load_model(model_name)
    digit_ids = [tok.encode(str(d), add_special_tokens=False)[0] for d in range(5)]

    def judge(pairs, progress=None):
        texts = [tok.apply_chat_template(judge_prompt(q, r), tokenize=False, add_generation_prompt=True) for q, r in pairs]
        out = [0.0] * len(texts)
        for done, idx in _batches(texts, batch_size):
            enc = tok([texts[i] for i in idx], return_tensors="pt", padding=True, truncation=True, max_length=3000).to(device)
            with torch.no_grad():
                # Only the last position is needed; asking for all logits wastes gigabytes.
                logits = model(**enc, logits_to_keep=1).logits[:, -1, :].float()
            probs = torch.softmax(logits[:, digit_ids], dim=-1)
            expected = (probs * torch.arange(5, device=device)).sum(-1)
            for i, v in zip(idx, expected.tolist()):
                out[i] = v
            del enc, logits, probs, expected
            _release(device)
            if progress:
                progress(done, len(texts), "judging")
        return out

    return judge


def make_answerer(model_name=ANSWER_MODEL, batch_size=4, max_new_tokens=220):
    import torch

    tok, model, device = _load_model(model_name)

    def answer(pairs, progress=None):
        texts = [tok.apply_chat_template([{"role": "user", "content": t}], tokenize=False, add_generation_prompt=True)
                 for _, t in pairs]
        out = [""] * len(texts)
        for done, idx in _batches(texts, batch_size):
            enc = tok([texts[i] for i in idx], return_tensors="pt", padding=True).to(device)
            with torch.no_grad():
                gen = model.generate(**enc, max_new_tokens=max_new_tokens, do_sample=False)
            for i, t in zip(idx, tok.batch_decode(gen[:, enc["input_ids"].shape[1]:], skip_special_tokens=True)):
                out[i] = t
            del enc, gen
            _release(device)
            if progress:
                progress(done, len(texts), "generating")
        return out

    return answer


def calibrate(rows, judge, seed, progress=None):
    pairs = [(r["prompt"], r["response"]) for r in rows]
    scores = judge(pairs, progress) if progress else judge(pairs)
    humans = [r["helpfulness"] for r in rows]
    rho = spearman(scores, humans)
    return {
        "n": len(rows), "spearman_vs_human_helpfulness": round(rho, 3),
        "ci95": bootstrap_corr(scores, humans, seed),
        "judge_mean": round(sum(scores) / len(scores), 3), "human_mean": round(sum(humans) / len(humans), 3),
        "usable": rho >= MIN_CORRELATION,
    }


def compress_all(rows, names, seed):
    methods = methods_mod.build_methods(with_query=False)
    methods = {k: v for k, v in methods.items() if k == "original" or k in names}
    return {(i, name): fn(r["prompt"], "", i, seed, []) for i, r in enumerate(rows) for name, fn in methods.items()}


def evaluate(rows, seed, answerer, judge, names=METHODS, progress=None):
    compressed = compress_all(rows, names, seed)
    variants = sorted({n for _, n in compressed})
    prompts = sorted({t for t in compressed.values()})
    answers = dict(zip(prompts, answerer([("", t) for t in prompts], progress)))
    jobs = sorted({(rows[i]["prompt"], answers[t]) for (i, _), t in compressed.items()})
    judged = dict(zip(jobs, judge(jobs, progress)))
    scores = {n: [judged[(rows[i]["prompt"], answers[compressed[(i, n)]])] for i in range(len(rows))] for n in variants}
    tokens = {n: sum(tokenizers.tokenize(compressed[(i, n)], "gpt-4o")["count"] for i in range(len(rows))) for n in variants}
    return compressed, scores, tokens


def report(rows, scores, tokens, seed):
    base, n = scores["original"], len(rows)
    out = {}
    for name, s in scores.items():
        out[name] = {
            "tokens_saved_pct": round(100 * (1 - tokens[name] / tokens["original"]), 2),
            "judge_mean": round(sum(s) / n, 3),
            "judge_score_retained": round(sum(s) / sum(base), 4),
            "retained_ci95": None if name == "original" else benchmark.bootstrap_ratio(s, base, seed),
        }
    return out


def run(n=100, seed=0, out=None, answerer=None, judge=None, progress=None):
    started = time.time()
    all_rows = load_slice()
    judge = judge or make_judge()
    calibration = calibrate(all_rows, judge, seed, progress)
    print("calibration:", json.dumps(calibration), flush=True)
    rows = all_rows[:n]
    answerer = answerer or make_answerer()
    compressed, scores, tokens = evaluate(rows, seed, answerer, judge, progress=progress)
    result = {
        "meta": {
            "experiment": "E8 human-rating quality check", "dataset": "nvidia/HelpSteer (CC-BY-4.0), seed-0 slice",
            "n": len(rows), "seed": seed, "answer_model": ANSWER_MODEL, "judge_model": JUDGE_MODEL,
            "date": date.today().isoformat(), "runtime_s": round(time.time() - started, 1),
            "conclusive": calibration["usable"],
            "limits": "Judge scores, not human ratings; no human rated the compressed outputs (see T7). "
                      "Compression is applied to the whole prompt; the judge sees the original request.",
        },
        "calibration": calibration,
        "methods": report(rows, scores, tokens, seed),
    }
    path = out or os.path.join(RESULTS_DIR, f"helpsteer_judge_n{len(rows)}_seed{seed}.json")
    with open(path, "w") as f:
        json.dump(result, f, indent=2)
    return result, path


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    res, path = run(args.n, args.seed, args.out, progress=lambda d, t, s: print(f"  {s}: {d}/{t}", flush=True) if d % 40 == 0 or d == t else None)
    print(json.dumps(res["calibration"], indent=2))
    for k, v in res["methods"].items():
        print(f"{k:22}{v['tokens_saved_pct']:>7}%  judge {v['judge_mean']}  retained {v['judge_score_retained']}  {v['retained_ci95']}")
    print("Saved", path)
