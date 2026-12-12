"""Does Toksnip's compression keep frontier models following instructions? (IFEval, checked by code.)

The earlier evidence used a small local model (Qwen2.5-1.5B) as the answerer. This runs the same
held-out IFEval half (n=271, split as in prose_eval) through OpenAI or Anthropic models, comparing the
original prompts with what users actually get from Toksnip.

Pre-registered (docs/frontier-eval.md, written before any run): a variant is SAFE on a model when it
keeps at least 95% of the instructions the original prompts got followed (retained >= 0.95) and the
paired-bootstrap 95% lower bound is at least 0.90. The claim "Auto is safe on frontier models" needs
`auto_medium` to be SAFE on every model run. Failures are published, not hidden.

It costs money, so it never runs by accident:
    python -m app.frontier_eval --model gpt-5-mini --dry-run        # prompts, calls, estimated cost
    OPENAI_API_KEY=... python -m app.frontier_eval --model gpt-5-mini --max-dollars 5 --yes
    ANTHROPIC_API_KEY=... python -m app.frontier_eval --model claude-haiku-5-5 --max-dollars 5 --yes

Answers are cached per model in data/ifeval/frontier_<model>.json, so an interrupted run resumes and
a re-score costs nothing. Results go to results/frontier_ifeval_<model>_n<n>.json.
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

from . import benchmark, compressor, pricing, services, tokenizers

ROOT = Path(__file__).resolve().parent.parent
IFEVAL = ROOT / "data" / "ifeval"
SAFE_FLOOR, SAFE_LOW = 0.95, 0.90
MAX_OUTPUT_TOKENS = 1024
ASSUMED_OUTPUT_TOKENS = 450  # for the cost estimate only; IFEval answers average a few hundred tokens
# Output prices, dollars per million tokens, approximate (December 2026), for the estimate only.
OUTPUT_PRICES = {"gpt-5": 10.0, "gpt-5-mini": 2.0, "gpt-4o": 10.0, "gpt-4o-mini": 0.60,
                 "claude-opus-5-5": 20.0, "claude-sonnet-5-5": 10.0, "claude-haiku-5-5": 0.50}


def provider_of(model):
    return "anthropic" if model.startswith("claude") else "openai"


def variants(prompts):
    """What a user gets: the original, rule cleanup, and Auto at light and medium."""
    auto = lambda p, level: services.compress_prompt(p, tokenizer_ids=["gpt-4o"], method="auto", level=level)["compressed"]
    return {
        "original": prompts,
        "rules": [compressor.compress(p)["compressed"] for p in prompts],
        "auto_light": [auto(p, "light") for p in prompts],
        "auto_medium": [auto(p, "medium") for p in prompts],
    }


def estimate(model, texts):
    unique = sorted(set(texts))
    tokens_in = sum(tokenizers.tokenize(t, "gpt-4o")["count"] for t in unique)
    price_in = (pricing.price_for(model) or (None,))[0]
    price_out = OUTPUT_PRICES.get(model)
    dollars = None
    if price_in is not None and price_out is not None:
        dollars = round(tokens_in * price_in / 1e6 + len(unique) * ASSUMED_OUTPUT_TOKENS * price_out / 1e6, 2)
    return {"calls": len(unique), "input_tokens": tokens_in, "estimated_dollars": dollars}


def _post(url, payload, headers, retries=5):
    for attempt in range(retries):
        request = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 500, 502, 503, 529) and attempt < retries - 1:
                time.sleep(2 ** attempt * 5)
                continue
            raise SystemExit(f"{exc.code} from the provider: {exc.read()[:300].decode('utf-8', 'replace')}")
    raise SystemExit("gave up after retries")


def answer(model, prompt):
    """One answer, default sampling settings of the model (as a user would call it)."""
    if provider_of(model) == "anthropic":
        reply = _post("https://api.anthropic.com/v1/messages",
                      {"model": model, "max_tokens": MAX_OUTPUT_TOKENS,
                       "messages": [{"role": "user", "content": prompt}]},
                      {"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01",
                       "content-type": "application/json"})
        text = "".join(b.get("text", "") for b in reply.get("content", []) if b.get("type") == "text")
        return text, reply.get("usage", {})
    reply = _post("https://api.openai.com/v1/chat/completions",
                  {"model": model, "max_completion_tokens": MAX_OUTPUT_TOKENS,
                   "messages": [{"role": "user", "content": prompt}]},
                  {"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}", "Content-Type": "application/json"})
    return reply["choices"][0]["message"].get("content") or "", reply.get("usage", {})


def score(rows, texts_by_variant, cache):
    from .prose_eval import followed

    base_flags = [followed(r, cache[t]) for r, t in zip(rows, texts_by_variant["original"])]
    base = [sum(f) for f in base_flags]
    base_tokens = sum(tokenizers.tokenize(t, "gpt-4o")["count"] for t in texts_by_variant["original"])
    report = {}
    for name, texts in texts_by_variant.items():
        flags = [followed(r, cache[t]) for r, t in zip(rows, texts)]
        got = [sum(f) for f in flags]
        low_high = benchmark.bootstrap_ratio(got, base, 0, rounds=2000)
        retained = sum(got) / sum(base) if sum(base) else 0.0
        saved = 100 * (1 - sum(tokenizers.tokenize(t, "gpt-4o")["count"] for t in texts) / base_tokens)
        report[name] = {
            "tokens_saved_pct": round(saved, 2),
            "instructions_followed": round(sum(got) / sum(len(f) for f in flags), 4),
            "retained": round(retained, 4), "retained_ci95": low_high,
            "prompts_fully_followed": round(sum(all(f) for f in flags) / len(flags), 4),
            "changed_prompts": sum(a != b for a, b in zip(texts, texts_by_variant["original"])),
            "safe": retained >= SAFE_FLOOR and low_high[0] >= SAFE_LOW,
        }
    return report


def run(model, limit=None, dry_run=False, max_dollars=None, yes=False):
    from .prose_eval import load_split

    rows = load_split("test")[:limit]
    by_variant = variants([r["prompt"] for r in rows])
    texts = [t for ts in by_variant.values() for t in ts]
    cost = estimate(model, texts)
    print(f"{model}: {len(rows)} prompts, {cost['calls']} distinct calls, {cost['input_tokens']:,} input tokens, "
          f"estimated ${cost['estimated_dollars']}", file=sys.stderr)
    if dry_run:
        return {"estimate": cost}, None
    if not yes:
        raise SystemExit("This spends money on the provider's API. Re-run with --yes (and --max-dollars).")
    if max_dollars is not None and (cost["estimated_dollars"] is None or cost["estimated_dollars"] > max_dollars):
        raise SystemExit(f"Estimated ${cost['estimated_dollars']} is over --max-dollars {max_dollars} (or unknown).")
    key = "ANTHROPIC_API_KEY" if provider_of(model) == "anthropic" else "OPENAI_API_KEY"
    if not os.getenv(key):
        raise SystemExit(f"Set {key}.")
    cache_path = IFEVAL / f"frontier_{model}.json"
    cache = json.loads(cache_path.read_text()) if cache_path.exists() else {}
    usage = {"input_tokens": 0, "output_tokens": 0}
    todo = [t for t in sorted(set(texts)) if t not in cache]
    started = time.time()
    for i, text in enumerate(todo, 1):
        cache[text], used = answer(model, text)
        usage["input_tokens"] += used.get("input_tokens") or used.get("prompt_tokens") or 0
        usage["output_tokens"] += used.get("output_tokens") or used.get("completion_tokens") or 0
        if i % 20 == 0 or i == len(todo):
            cache_path.write_text(json.dumps(cache))
            print(f"  {i}/{len(todo)} answered, {(time.time() - started) / i:.1f}s each", file=sys.stderr)
    result = {"methods": score(rows, by_variant, cache), "meta": {
        "experiment": "Toksnip compression on IFEval with a frontier answer model", "split": "test",
        "n": len(rows), "answer_model": model, "date": date.today().isoformat(),
        "pass_mark": {"retained_at_least": SAFE_FLOOR, "ci95_lower_at_least": SAFE_LOW},
        "provider_usage_this_run": usage, "estimate": cost}}
    result["meta"]["auto_medium_safe"] = result["methods"]["auto_medium"]["safe"]
    out = ROOT / "results" / f"frontier_ifeval_{model}_n{len(rows)}.json"
    out.write_text(json.dumps(result, indent=2))
    return result, out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True)
    ap.add_argument("--limit", type=int, default=None, help="first N held-out prompts (default: all 271)")
    ap.add_argument("--dry-run", action="store_true", help="estimate calls and cost; call nothing")
    ap.add_argument("--max-dollars", type=float, default=None)
    ap.add_argument("--yes", action="store_true", help="confirm spending money on the provider's API")
    args = ap.parse_args()
    result, path = run(args.model, args.limit, args.dry_run, args.max_dollars, args.yes)
    if path:
        for name, m in result["methods"].items():
            print(f"{name:14}{m['tokens_saved_pct']:>8}% saved  retained {m['retained']}  CI {m['retained_ci95']}"
                  f"  {'SAFE' if m['safe'] else 'not safe'}")
        print("Saved", path)
    else:
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
