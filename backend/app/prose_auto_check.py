"""Check what `auto` actually ships for ordinary prompts: LLMLingua-2 light WITH rule sentences locked.

Same held-out prompts, answering model, cache and pass mark as app/prose_eval.py (see app/prose.py).
Run: python -m app.prose_auto_check [--variant clean_first]
`clean_first` also measures the follow-up candidate written up in app/prose.py: filler removed first.
"""
import argparse
import json

from . import improved, lm_pruner, prose, prose_eval

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", choices=["shipped", "clean_first"], default="shipped")
    args = ap.parse_args()
    rows = prose_eval.load_split("test")
    prompts = [r["prompt"] for r in rows]
    variants = {
        "original": prompts,
        "auto_prose": [lm_pruner.prune(p, "light", improved.rule_spans(p), keep_risky=True,
                                       scorer=prose.ll2_scorer)["compressed"] for p in prompts],
    }
    if args.variant == "clean_first":
        variants["auto_clean_first"] = [prose.clean_then_prune(p, prose.ll2_scorer) for p in prompts]
    cache = json.loads(prose_eval.ANSWERS.read_text())
    for name, texts in variants.items():
        if name != "original":
            prose_eval.generate(texts, cache, prose_eval.ANSWERS, label=name)
    result = prose_eval.score(rows, variants, cache)
    result["meta"] = {"experiment": f"prose: the combination auto ships ({args.variant})", "n": len(rows),
                      "answer_model": prose_eval.MODEL}
    suffix = "" if args.variant == "shipped" else f"_{args.variant}"
    path = prose_eval.ROOT / "results" / f"prose_ifeval_auto{suffix}_n{len(rows)}.json"
    path.write_text(json.dumps(result, indent=2))
    prose_eval.print_table(result)
    print("Saved", path)
