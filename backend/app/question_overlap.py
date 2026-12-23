"""E1b: why does question-conditioned scoring hurt?

Hypothesis (from the E1 benchmarks): a language model that has just read the question finds the
context words that repeat the question easy to predict, so the "keep the surprising words" rule
prunes exactly the words that tie the context to the question.

Part A (mechanism), no answering model: for each example, score the context three ways:
  * plain      distilgpt2 with no question (what lm_safe uses),
  * blank      the Qwen scorer with an empty question (isolates the model change),
  * question   the Qwen scorer conditioned on the real question (what question_lm_safe uses).
Then measure, among context words that repeat a question term, how much lower their surprisal is
and how often each scorer would prune them at each level, against the same rate for other words.

Part B (intervention): rerun question_lm_safe with the question-repeating words locked, and run
the same lock on the plain scorer as a control, then answer with the SQuAD extractive model and
compare quality retained at the same token savings.

Pre-registered verdict (written before running):
  confirmed     Part A: at medium, question-conditioned scoring prunes question-repeating words
                at least 1.5x as often as the blank scorer does (the aggressive ratio is reported
                but not tested, because both scorers already prune about 75% of words there and the
                ratio cannot exceed about 1.3; this rule was adjusted after a 5-example smoke run
                showed that ceiling, before any full run); and Part B: locking them raises question_lm_safe
                quality retained by at least 5 points with the intervals of locked and unlocked
                not overlapping at medium or aggressive.
  rejected      Part A medium ratio under 1.2, or Part B improves by under 2 points.
  inconclusive  anything else.

Run: python -m app.question_overlap --n 200 --seed 0
"""
import argparse
import json
import os
import statistics
import time
from datetime import date
from functools import lru_cache

from . import benchmark, lm_pruner, tokenizers

LEVELS = ("medium", "aggressive")
RESULTS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "results")


@lru_cache(maxsize=8192)
def _plain(text):
    return tuple(lm_pruner.token_surprisals(text))


@lru_cache(maxsize=8192)
def _blank(text):
    return tuple(lm_pruner.question_token_surprisals(text, ""))


@lru_cache(maxsize=8192)
def _asked(text, question):
    return tuple(lm_pruner.question_token_surprisals(text, question))


def overlap_flags(text, question, words):
    """True for context words that repeat a content term of the question."""
    terms = set(lm_pruner._terms(question))
    flags = []
    for w in words:
        pieces = lm_pruner._terms(w["text"])
        flags.append(any(p in terms for p in pieces))
    return flags


def select_dropped(text, words, level, locked):
    """The same selection rule as lm_pruner.prune, returning the dropped word indices."""
    ratio = lm_pruner.LEVELS[level]
    droppable = [i for i, is_locked in enumerate(locked) if not is_locked]
    n_drop = min(round(ratio * len(words)), len(droppable))
    return set(sorted(droppable, key=lambda i: (words[i]["score"], i))[:n_drop])


def analyse(examples):
    """Part A. Per scorer: mean surprisal and prune rate for overlap vs other words."""
    scorers = {
        "plain": lambda t, q: list(_plain(t)),
        "blank": lambda t, q: list(_blank(t)),
        "question": lambda t, q: list(_asked(t, q)),
    }
    stats = {
        name: {
            "sur_overlap": [], "sur_other": [],
            **{f"pruned_{lvl}_{kind}": [0, 0] for lvl in LEVELS for kind in ("overlap", "other")},
        }
        for name in scorers
    }
    n_overlap = n_words = 0
    for ex in examples:
        text, question = ex["text"], ex["question"]
        for name, scorer in scorers.items():
            words = lm_pruner.words_with_scores(text, lambda t: scorer(t, question))
            flags = overlap_flags(text, question, words)
            risky = lm_pruner._risky_word_mask(text, words)
            for w, f in zip(words, flags):
                (stats[name]["sur_overlap"] if f else stats[name]["sur_other"]).append(w["score"])
            for lvl in LEVELS:
                dropped = select_dropped(text, words, lvl, risky)
                for i, f in enumerate(flags):
                    if risky[i]:
                        continue  # locked words can never be pruned; compare droppable words only
                    cell = stats[name][f"pruned_{lvl}_{'overlap' if f else 'other'}"]
                    cell[0] += i in dropped
                    cell[1] += 1
            if name == "plain":
                n_overlap += sum(flags)
                n_words += len(flags)
    out = {"overlap_share_of_words": round(n_overlap / n_words, 4)}
    for name, s in stats.items():
        row = {
            "mean_surprisal_overlap": round(statistics.mean(s["sur_overlap"]), 3),
            "mean_surprisal_other": round(statistics.mean(s["sur_other"]), 3),
        }
        for lvl in LEVELS:
            for kind in ("overlap", "other"):
                d, t = s[f"pruned_{lvl}_{kind}"]
                row[f"pruned_{lvl}_{kind}"] = round(d / t, 4) if t else None
        out[name] = row
    for lvl in LEVELS:
        ratio_q = out["question"][f"pruned_{lvl}_overlap"] / max(out["blank"][f"pruned_{lvl}_overlap"], 1e-9)
        out[f"overlap_prune_ratio_question_vs_blank_{lvl}"] = round(ratio_q, 3)
    return out


def locked_variants(examples, level, scorer_name, lock_overlap):
    """Compressed text for each example for one scorer, with or without overlap words locked."""
    texts = []
    for ex in examples:
        text, question = ex["text"], ex["question"]
        scorer = {"plain": lambda t: list(_plain(t)), "question": lambda t: list(_asked(t, question))}[scorer_name]
        spans = []
        if lock_overlap:
            words = lm_pruner.words_with_scores(text, scorer)
            spans = [{"start": w["start"], "end": w["end"]}
                     for w, f in zip(words, overlap_flags(text, question, words)) if f]
        texts.append(lm_pruner.prune(text, level, spans, keep_risky=True, scorer=scorer)["compressed"])
    return texts


def intervene(examples, model, seed):
    """Part B. SQuAD F1 retained for unlocked and locked variants of both scorers."""
    answerer = benchmark.make_extractive_qa(model)
    variants = {"original": [ex["text"] for ex in examples]}
    for lvl in LEVELS:
        for scorer_name in ("plain", "question"):
            for lock in (False, True):
                variants[f"{scorer_name}_{lvl}{'_overlap_locked' if lock else ''}"] = locked_variants(
                    examples, lvl, scorer_name, lock)
    pairs = sorted({(ex["question"], t) for texts in variants.values() for ex, t in zip(examples, texts)})
    answers = dict(zip(pairs, answerer(pairs)))
    scores, tokens = {}, {}
    for name, texts in variants.items():
        scores[name] = [
            benchmark.best_over_golds(benchmark.f1_score, answers[(ex["question"], t)], ex["golds"])
            for ex, t in zip(examples, texts)
        ]
        tokens[name] = sum(benchmark.prompt_tokens(ex["question"], t) for ex, t in zip(examples, texts))
    base, n = scores["original"], len(examples)
    report = {}
    for name in variants:
        mean = sum(scores[name]) / n
        report[name] = {
            "tokens_saved_pct": round(100 * (1 - tokens[name] / tokens["original"]), 2),
            "f1": round(mean, 4),
            "quality_retained": round(mean / (sum(base) / n), 4),
            "quality_retained_ci95": None if name == "original" else benchmark.bootstrap_ratio(scores[name], base, seed),
        }
    return report


def verdict(part_a, part_b):
    ratios = [part_a[f"overlap_prune_ratio_question_vs_blank_{lvl}"] for lvl in LEVELS]
    gains = {}
    separated = {}
    for lvl in LEVELS:
        unlocked, locked = part_b[f"question_{lvl}"], part_b[f"question_{lvl}_overlap_locked"]
        gains[lvl] = round(100 * (locked["quality_retained"] - unlocked["quality_retained"]), 2)
        separated[lvl] = locked["quality_retained_ci95"][0] > unlocked["quality_retained_ci95"][1]
    mechanism_strong = ratios[0] >= 1.5  # medium; aggressive is ceiling-limited
    repair_strong = any(gains[l] >= 5 and separated[l] for l in LEVELS)
    if mechanism_strong and repair_strong:
        label = "confirmed"
    elif ratios[0] < 1.2 or max(gains.values()) < 2:
        label = "rejected"
    else:
        label = "inconclusive"
    return {"label": label, "prune_ratios": ratios, "locking_gain_points": gains, "intervals_separated": separated}


def run(n=200, seed=0, model=None, out=None):
    started = time.time()
    model = model or benchmark.DEFAULT_MODELS["squad"]
    examples = benchmark.load_examples("squad", n, seed)
    part_a = analyse(examples)
    part_b = intervene(examples, model, seed)
    result = {
        "meta": {"experiment": "E1b question-overlap test", "task": "squad", "n": len(examples), "seed": seed,
                 "answer_model": model, "date": date.today().isoformat(),
                 "runtime_s": round(time.time() - started, 1),
                 "scorers": "plain = distilgpt2; blank/question = Qwen2.5-0.5B-Instruct with empty/real question",
                 "tokenizer": tokenizers.SUPPORTED["gpt-4o"]["label"]},
        "mechanism": part_a, "intervention": part_b, "verdict": verdict(part_a, part_b),
    }
    path = out or os.path.join(RESULTS_DIR, f"e1b_question_overlap_n{len(examples)}_seed{seed}.json")
    with open(path, "w") as f:
        json.dump(result, f, indent=2)
    return result, path


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--model", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    res, path = run(args.n, args.seed, args.model, args.out)
    print(json.dumps(res["mechanism"], indent=2))
    for k, v in res["intervention"].items():
        print(f"{k:42}{v['tokens_saved_pct']:>7}%  F1 {v['f1']}  retained {v['quality_retained']}  {v['quality_retained_ci95']}")
    print("verdict:", res["verdict"])
    print("Saved", path)
