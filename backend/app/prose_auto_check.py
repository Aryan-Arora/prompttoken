"""Check what `auto` actually ships for ordinary prompts: LLMLingua-2 light WITH rule sentences locked.

Same held-out prompts, answering model, cache and pass mark as app/prose_eval.py (see app/prose.py).
Run: python -m app.prose_auto_check
"""
import json

from . import improved, lm_pruner, prose, prose_eval

if __name__ == "__main__":
    rows = prose_eval.load_split("test")
    prompts = [r["prompt"] for r in rows]
    variants = {
        "original": prompts,
        "auto_prose": [lm_pruner.prune(p, "light", improved.rule_spans(p), keep_risky=True,
                                       scorer=prose.ll2_scorer)["compressed"] for p in prompts],
    }
    cache = json.loads(prose_eval.ANSWERS.read_text())
    prose_eval.generate(variants["auto_prose"], cache, prose_eval.ANSWERS, label="answering")
    result = prose_eval.score(rows, variants, cache)
    result["meta"] = {"experiment": "prose: the combination auto ships", "n": len(rows),
                      "answer_model": prose_eval.MODEL}
    path = prose_eval.ROOT / "results" / f"prose_ifeval_auto_n{len(rows)}.json"
    path.write_text(json.dumps(result, indent=2))
    prose_eval.print_table(result)
    print("Saved", path)
