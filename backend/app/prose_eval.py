"""Do compressed prompts still get their instructions followed? (IFEval, checked by code.)

The pass mark is in app/prose.py. The 541 prompts are split once (seed 0): a development half for any
later iteration, and a held-out half that the pass mark is applied to.

Needs the Google checker in data/ifeval/instruction_following_eval and nltk, langdetect, absl-py,
immutabledict. Run: python -m app.prose_eval --split test
Answers are cached in data/ifeval/answers.json, so an interrupted run resumes.
"""
import argparse
import json
import os
import random
import sys
import time
from datetime import date
from pathlib import Path

from . import benchmark, compressor, lm_pruner, methods as methods_mod, prose, tokenizers

ROOT = Path(__file__).resolve().parent.parent
IFEVAL = ROOT / "data" / "ifeval"
ANSWERS = IFEVAL / "answers.json"
MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
SAFE_FLOOR, SAFE_LOW, MIN_SAVED = 0.95, 0.90, 5.0


def load_split(split):
    from datasets import load_dataset

    rows = sorted(load_dataset("google/IFEval", split="train"), key=lambda r: r["key"])
    random.Random(0).shuffle(rows)
    half = len(rows) // 2
    return rows[:half] if split == "dev" else rows[half:]


def followed(row, response):
    """One boolean per instruction, strict checking."""
    sys.path.insert(0, str(IFEVAL))
    import nltk
    from instruction_following_eval import instructions_registry

    if str(IFEVAL / "nltk_data") not in nltk.data.path:
        nltk.data.path.insert(0, str(IFEVAL / "nltk_data"))
    out = []
    for i, iid in enumerate(row["instruction_id_list"]):
        check = instructions_registry.INSTRUCTION_DICT[iid](iid)
        kwargs = {k: v for k, v in row["kwargs"][i].items() if v is not None}
        check.build_description(**kwargs)  # same call order as Google's evaluation_lib
        args = check.get_instruction_args()
        if args and "prompt" in args:
            check.build_description(prompt=row["prompt"])
        out.append(bool(response.strip() and check.check_following(response)))
    return out


def generate(texts, cache, cache_path, system=None, max_new_tokens=512, batch_size=16, label=""):
    """Greedy answers for texts not already cached."""
    import torch

    from .quality_judge import _load_model, _release

    todo = sorted({t for t in texts if t not in cache}, key=len)
    if not todo:
        return
    tok, model, device = _load_model(MODEL)
    head = [{"role": "system", "content": system}] if system else []
    start = time.time()
    for lo in range(0, len(todo), batch_size):
        batch = todo[lo:lo + batch_size]
        chats = [tok.apply_chat_template(head + [{"role": "user", "content": t}], tokenize=False,
                                         add_generation_prompt=True) for t in batch]
        enc = tok(chats, return_tensors="pt", padding=True).to(device)
        with torch.no_grad():
            gen = model.generate(**enc, max_new_tokens=max_new_tokens, do_sample=False)
        for t, a in zip(batch, tok.batch_decode(gen[:, enc["input_ids"].shape[1]:], skip_special_tokens=True)):
            cache[t] = a
        del enc, gen
        _release(device)
        if lo % (batch_size * 10) == 0 or lo + batch_size >= len(todo):
            cache_path.write_text(json.dumps(cache))
            done = lo + len(batch)
            print(f"  {label} {done}/{len(todo)}  {(time.time() - start) / done:.2f}s each", flush=True)
    cache_path.write_text(json.dumps(cache))


def build_variants(rows):
    prompts = [r["prompt"] for r in rows]
    surprisal = methods_mod.cached_surprisals
    v = {"original": prompts}
    v["whitespace_only"] = [methods_mod._whitespace_perturb(p, 0, i) for i, p in enumerate(prompts)]
    v["rules"] = [compressor.compress(p)["compressed"] for p in prompts]
    v["filler"] = [prose.strip_filler(p) for p in prompts]
    scorers = {"lm": surprisal, "ll2": prose.ll2_scorer}
    def pruned(level, scorer):
        return [lm_pruner.prune(p, level, [], keep_risky=True, scorer=scorer)["compressed"] for p in prompts]

    def locked(level, scorer):
        return [prose.prune_locked(p, level, scorer) for p in prompts]

    v["lm_safe_light"] = pruned("light", surprisal)  # today's method
    v["lm_safe_medium"] = pruned("medium", surprisal)  # today's method, default level
    v["lm_locked_medium"] = locked("medium", surprisal)
    v["ll2_safe_light"] = pruned("light", prose.ll2_scorer)
    v["ll2_locked_light"] = locked("light", prose.ll2_scorer)
    v["ll2_locked_medium"] = locked("medium", prose.ll2_scorer)
    v["random_medium"] = [
        lm_pruner.prune(p, "medium", [], keep_risky=False, scorer=methods_mod._random_scorer(0, i, "medium"))["compressed"]
        for i, p in enumerate(prompts)]
    return v


def run(split="test", limit=None):
    started = time.time()
    rows = load_split(split)[:limit]
    prompts = [r["prompt"] for r in rows]
    variants = build_variants(rows)
    rewrite_path = IFEVAL / "rewrites.json"
    rewrites = json.loads(rewrite_path.read_text()) if rewrite_path.exists() else {}
    generate(prompts, rewrites, rewrite_path, system=prose.REWRITE_SYSTEM, max_new_tokens=256, label="rewriting")
    accepted = [prose.rewrite_is_safe(p, rewrites[p].strip()) for p in prompts]
    variants["rewrite_checked"] = [rewrites[p].strip() if ok else p for p, ok in zip(prompts, accepted)]

    cache = json.loads(ANSWERS.read_text()) if ANSWERS.exists() else {}
    generate([t for texts in variants.values() for t in texts], cache, ANSWERS, label="answering")
    result = score(rows, variants, cache)
    result["meta"] = {
        "experiment": "prose compression on IFEval", "split": split, "n": len(rows), "answer_model": MODEL,
        "rewrites_accepted": sum(accepted), "date": date.today().isoformat(),
        "runtime_s": round(time.time() - started, 1),
    }
    out = ROOT / "results" / f"prose_ifeval_{split}_n{len(rows)}.json"
    out.write_text(json.dumps(result, indent=2))
    return result, out


def score(rows, variants, cache):
    from . import ranker

    base_flags = [followed(r, cache[t]) for r, t in zip(rows, variants["original"])]
    base = [sum(f) for f in base_flags]
    base_tokens = sum(tokenizers.tokenize(t, "gpt-4o")["count"] for t in variants["original"])
    device = ranker._device()
    originals = ranker._run_batches("mini", device, [cache[t] or "." for t in variants["original"]], None)
    report = {}
    for name, texts in variants.items():
        flags = [followed(r, cache[t]) for r, t in zip(rows, texts)]
        got = [sum(f) for f in flags]
        answers = ranker._run_batches("mini", device, [cache[t] or "." for t in texts], None)
        low_high = benchmark.bootstrap_ratio(got, base, 0, rounds=2000)
        saved = 100 * (1 - sum(tokenizers.tokenize(t, "gpt-4o")["count"] for t in texts) / base_tokens)
        retained = sum(got) / sum(base)
        report[name] = {
            "tokens_saved_pct": round(saved, 2),
            "instructions_followed": round(sum(got) / sum(len(f) for f in flags), 4),
            "retained": round(retained, 4), "retained_ci95": low_high,
            "prompts_fully_followed": round(sum(all(f) for f in flags) / len(flags), 4),
            "answer_similarity": round(sum(float((a * b).sum()) for a, b in zip(answers, originals)) / len(rows), 4),
            "changed_prompts": sum(a != b for a, b in zip(texts, variants["original"])),
            "safe": retained >= SAFE_FLOOR and low_high[0] >= SAFE_LOW,
            "worth_using": retained >= SAFE_FLOOR and low_high[0] >= SAFE_LOW and saved >= MIN_SAVED,
            "per_prompt_followed": got,
        }
    return {"methods": report}


def print_table(result):
    print(f"{'method':20}{'saved%':>8}{'retained':>10}{'95% CI':>18}{'similarity':>12}  verdict")
    for name, m in result["methods"].items():
        verdict = "worth using" if m["worth_using"] else "safe" if m["safe"] else ""
        print(f"{name:20}{m['tokens_saved_pct']:>8}{m['retained']:>10}{str(m['retained_ci95']):>18}"
              f"{m['answer_similarity']:>12}  {verdict}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["dev", "test"], default="test")
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()
    res, path = run(args.split, args.limit)
    print_table(res)
    print("Saved", path)
