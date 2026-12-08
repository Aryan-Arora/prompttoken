"""Can an AI still find the problem in a compacted log?

Real log windows (LogHub) get one planted problem whose answer is a random value, so it cannot be
guessed. Four kinds, 25% each:
  detail   the answer is inside the error line
  nearby   the cause is an ordinary line two or three lines before the error
  distant  the cause is a one-off ordinary line 40 or more lines before the error
  outlier  the cause is one unusual value among many look-alike routine lines (compaction is expected
           to FAIL here: it drops routine values)
Each case is asked on: the full window, medium, aggressive, and two controls cut to the size of the
medium version (the last lines only, as people often paste; and random lines).

Pass mark, written before any run, for `medium`:
  overall (all four kinds) at least 90% of the full-log accuracy retained, paired 95% lower end 85% or
  more, and better than both controls. If full-log accuracy is under 50% the run is inconclusive.
Limits: planted problems are cleaner than real incidents, and the answerer is a small model.

Run: python -m app.logs_debug --trials 6
"""
import argparse
import json
import random
import re
import time
from datetime import date
from pathlib import Path

from . import benchmark, logs, tokenizers

ROOT = Path(__file__).resolve().parent.parent
MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
KINDS = ("detail", "nearby", "distant", "outlier")
VARIANTS = ("full", "medium", "aggressive", "tail", "random_lines")
WINDOW = 100
SYSTEM = "You are debugging from a log. Answer with only the value asked for, nothing else."


def _prefix(line):
    found = logs._VOLATILE_RE.search(line)
    return found.group() if found else "2026-12-07 10:00:00"


def make_case(lines, kind, rng):
    """(window text with the planted problem, question, answer)."""
    start = rng.randrange(0, len(lines) - WINDOW)
    window = lines[start:start + WINDOW]
    at = rng.randrange(60, WINDOW - 5)

    def put(index, level, message):
        window.insert(index, f"{_prefix(window[min(index, len(window) - 1)])} {level} {message}")

    if kind == "detail":
        answer = f"db-{rng.randint(10, 99)}.internal:{rng.randint(2000, 9999)}"
        put(at, "ERROR", f"payment worker failed: connection refused by {answer}")
        question = "Which host and port refused the payment worker's connection?"
    elif kind in ("nearby", "distant"):
        answer = str(rng.randint(2, 97))
        gap = rng.randint(2, 3) if kind == "nearby" else rng.randint(40, 55)
        put(at, "ERROR", "request rejected: connection pool exhausted")
        put(at - gap, "INFO", f"configuration reloaded, connection pool size set to {answer}")
        question = "What was the connection pool size set to before the pool ran out?"
    else:
        answer = f"/api/export-{rng.randint(100, 999)}"
        spots = sorted(rng.sample(range(len(window)), 25))
        slow = spots[rng.randrange(8, 20)]
        for offset, spot in enumerate(spots):
            path = answer if spot == slow else f"/api/{rng.choice(['items', 'users', 'orders', 'health'])}"
            took = rng.randint(28000, 59000) if spot == slow else rng.randint(5, 90)
            put(spot + offset, "INFO", f"served request path={path} duration_ms={took}")
        put(len(window) - 3, "ERROR", "client gave up waiting for a response")
        question = "Which request path took far longer than the others?"
    return "\n".join(window), question, answer


def _cut(text, budget, rng=None):
    """Controls: keep whole lines up to `budget` characters, from the end or at random."""
    lines = text.split("\n")
    order = list(range(len(lines)))[::-1]
    if rng:
        rng.shuffle(order)
    keep, used = set(), 0
    for i in order:
        if used + len(lines[i]) + 1 <= budget:
            keep.add(i)
            used += len(lines[i]) + 1
    return "\n".join(lines[i] for i in sorted(keep))


def build(trials, seed=0):
    files = sorted((ROOT / "data" / "loghub").glob("*_2k.log"))
    cases = []
    for f in files:
        lines = [x for x in f.read_text(errors="replace").replace("\r\n", "\n").split("\n") if x.strip()]
        for kind in KINDS:
            for trial in range(trials):
                rng = random.Random(f"{seed}-{f.name}-{kind}-{trial}")
                full, question, answer = make_case(lines, kind, rng)
                medium = logs.compact(full, "medium")
                cases.append({
                    "log": f.name.split("_")[0], "kind": kind, "question": question, "answer": answer,
                    "full": full, "medium": medium, "aggressive": logs.compact(full, "aggressive"),
                    "tail": _cut(full, len(medium)), "random_lines": _cut(full, len(medium), rng),
                })
    return cases


def found(reply, answer):
    return re.search(r"(?<![\w.-])" + re.escape(answer) + r"(?![\w-])", reply) is not None


def _batches(prompts, batch_size, max_chars=36000):
    """Up to batch_size prompts, fewer when they are long, so padded batches fit in 16 GB."""
    batch = []
    for p in prompts:  # already sorted by length, so p is the longest in the batch
        if batch and (len(batch) == batch_size or (len(batch) + 1) * len(p[0]) > max_chars):
            yield batch
            batch = []
        batch.append(p)
    if batch:
        yield batch


def ask(cases, batch_size=4, max_new_tokens=24):
    import torch

    from .quality_judge import _load_model, _release

    tok, model, device = _load_model(MODEL)
    prompts = sorted({(c[v], c["question"]) for c in cases for v in VARIANTS}, key=lambda p: len(p[0]))
    replies, start, shown = {}, time.time(), 0
    for batch in _batches(prompts, batch_size):
        chats = [tok.apply_chat_template(
            [{"role": "system", "content": SYSTEM},
             {"role": "user", "content": f"Log:\n{log}\n\nQuestion: {q}"}],
            tokenize=False, add_generation_prompt=True) for log, q in batch]
        enc = tok(chats, return_tensors="pt", padding=True).to(device)
        with torch.no_grad():
            gen = model.generate(**enc, max_new_tokens=max_new_tokens, do_sample=False)
        replies.update(zip(batch, tok.batch_decode(gen[:, enc["input_ids"].shape[1]:], skip_special_tokens=True)))
        del enc, gen
        _release(device)
        done = len(replies)
        if done - shown >= 50 or done == len(prompts):
            shown = done
            print(f"  asking {done}/{len(prompts)}  {(time.time() - start) / done:.2f}s each", flush=True)
    return replies


def report(cases, replies, seed=0):
    count = lambda t: tokenizers.tokenize(t, "gpt-4o")["count"]
    base = [float(found(replies[(c["full"], c["question"])], c["answer"])) for c in cases]
    out = {}
    for v in VARIANTS:
        got = [float(found(replies[(c[v], c["question"])], c["answer"])) for c in cases]
        out[v] = {
            "tokens_saved_pct": round(100 * (1 - sum(count(c[v]) for c in cases)
                                             / sum(count(c["full"]) for c in cases)), 1),
            "accuracy": round(sum(got) / len(got), 4),
            "retained": round(sum(got) / sum(base), 4) if sum(base) else None,
            "retained_ci95": None if v == "full" else benchmark.bootstrap_ratio(got, base, seed, rounds=2000),
            "accuracy_by_kind": {k: round(sum(g for g, c in zip(got, cases) if c["kind"] == k)
                                          / sum(c["kind"] == k for c in cases), 4) for k in KINDS},
            "answer_still_present": round(sum(c["answer"] in c[v] for c in cases) / len(cases), 4),
        }
    medium = out["medium"]
    if out["full"]["accuracy"] < 0.5:
        verdict = "inconclusive: the model cannot do the task even on the full log"
    elif (medium["retained"] >= 0.9 and medium["retained_ci95"][0] >= 0.85
          and medium["accuracy"] > max(out["tail"]["accuracy"], out["random_lines"]["accuracy"])):
        verdict = "pass"
    else:
        verdict = "fail"
    return {"variants": out, "verdict": verdict}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=6)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    began = time.time()
    cases = build(args.trials, args.seed)
    replies = ask(cases)
    result = report(cases, replies, args.seed)
    result["meta"] = {"experiment": "debugging from compacted logs", "cases": len(cases), "answer_model": MODEL,
                      "seed": args.seed, "date": date.today().isoformat(), "runtime_s": round(time.time() - began, 1)}
    path = ROOT / "results" / f"logs_debug_n{len(cases)}_seed{args.seed}.json"
    path.write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
    print("Saved", path)
