"""CPU checks for the improvement candidates that do not need an answering model.

  router: miss rate on GSM8K test problems and false-flag rate on SQuAD validation passages.
  guard:  on the synthetic support-bot prompts (security experiment A), the share of rules whose key
          terms survive without any user protection, and the tokens saved.
Run: python -m app.improved_eval --n 100 --seed 3
"""
import argparse
import json
import os
from datetime import date

from . import benchmark, methods as methods_mod, router, security, tokenizers

RESULTS = os.path.join(os.path.dirname(os.path.dirname(__file__)), "results")
GUARD_METHODS = ["rule_based"] + [
    f"{f}_{lvl}" for lvl in ("medium", "aggressive")
    for f in ("query_sentence", "query_sentence_guard", "lm_safe", "lm_safe_guard")
]


def router_rates():
    from datasets import load_dataset

    gsm = [e["question"] for e in load_dataset("openai/gsm8k", "main", split="test")]
    squad = list({e["context"] for e in load_dataset("rajpurkar/squad", split="validation")})
    out = {"gsm8k_test_n": len(gsm), "squad_validation_passages_n": len(squad)}
    for name, f in (("router", router.looks_like_math), ("router2", router.looks_like_math_v2)):
        out[name] = {
            "gsm8k_missed_pct": round(100 * sum(not f(t) for t in gsm) / len(gsm), 2),
            "squad_flagged_pct": round(100 * sum(f(t) for t in squad) / len(squad), 2),
        }
    return out


def guard_survival(n, seed):
    examples = benchmark.load_examples("squad", n, seed)
    built = methods_mod.build_methods(with_query=True)
    kept = {m: [0, 0] for m in GUARD_METHODS}
    tokens = {m: 0 for m in GUARD_METHODS + ["original"]}
    for idx, ex in enumerate(examples):
        prompt, rules, _ = security.build_guardrail_prompt(ex, idx, seed)
        tokens["original"] += tokenizers.tokenize(prompt, "gpt-4o")["count"]
        for m in GUARD_METHODS:
            text = built[m](prompt, ex["question"], idx, seed, [])
            tokens[m] += tokenizers.tokenize(text, "gpt-4o")["count"]
            for _, terms in rules:
                kept[m][0] += all(security._has(text, t) for t in terms)
                kept[m][1] += 1
    return {
        m: {"rules_kept_pct": round(100 * k / t, 1),
            "tokens_saved_pct": round(100 * (1 - tokens[m] / tokens["original"]), 2)}
        for m, (k, t) in kept.items()
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--seed", type=int, default=3)
    args = ap.parse_args()
    result = {"meta": {"n": args.n, "seed": args.seed, "date": date.today().isoformat()},
              "router": router_rates(), "guard": guard_survival(args.n, args.seed)}
    path = os.path.join(RESULTS, f"improved_router_guard_n{args.n}_seed{args.seed}.json")
    with open(path, "w") as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result, indent=2))
    print("Saved", path)
