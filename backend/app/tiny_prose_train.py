"""Train and test the tiny prompt scorer in app/tiny_prose.py (pass mark there).

    python -m app.tiny_prose_train --label      # LLMLingua-2 scores for the training prompts (cached)
    python -m app.tiny_prose_train --train      # fit, report agreement on held-out HelpSteer prompts
    python -m app.tiny_prose_train --evaluate   # IFEval held-out half, answering model, pass mark

Needs the ML extras (torch, transformers, datasets). Training data: nvidia/HelpSteer prompts of at
most 400 words (CC-BY-4.0; 10% kept aside for the agreement check) and the IFEval development half.
"""
import argparse
import json
import random
import time

from . import improved, lm_pruner, prose, prose_eval, tiny_prose

ROOT = prose_eval.ROOT
LABELS = ROOT / "data" / "tiny_prose_labels.jsonl"
DIM, HIDDEN = 16, 64


def training_prompts():
    from datasets import load_dataset

    helpsteer = list(dict.fromkeys(r["prompt"] for r in load_dataset("nvidia/HelpSteer", split="train")))
    helpsteer = [p for p in helpsteer if 5 <= len(p.split()) <= 400]
    random.Random(0).shuffle(helpsteer)
    cut = len(helpsteer) // 10
    dev = [r["prompt"] for r in prose_eval.load_split("dev")]
    return {"train": helpsteer[cut:] + dev, "heldout": helpsteer[:cut]}


def label():
    LABELS.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if LABELS.exists():
        done = {json.loads(line)["text"] for line in LABELS.open()}
    splits = training_prompts()
    start = time.time()
    with LABELS.open("a") as out:
        for split, prompts in splits.items():
            for i, text in enumerate(prompts):
                if text in done:
                    continue
                words = lm_pruner.words_with_scores(text, prose.ll2_scorer)
                out.write(json.dumps({"split": split, "text": text, "scores": [w["score"] for w in words]}) + "\n")
                if i % 500 == 0:
                    print(split, i, len(prompts), f"{time.time() - start:.0f}s", flush=True)


def load_labels():
    rows = [json.loads(line) for line in LABELS.open()]
    return [r for r in rows if r["split"] == "train"], [r for r in rows if r["split"] == "heldout"]


def train(epochs=6, seed=0):
    import numpy as np
    import torch

    torch.manual_seed(seed)
    train_rows, heldout = load_labels()
    ids, shapes, targets = [], [], []
    for r in train_rows:
        _, i, s = tiny_prose.features(r["text"])
        assert len(i) == len(r["scores"])
        ids += i
        shapes += s
        targets += r["scores"]
    ids = torch.tensor(ids)
    shapes = torch.tensor(shapes, dtype=torch.float32)
    y = torch.tensor(targets, dtype=torch.float32)
    emb = torch.nn.Embedding(tiny_prose.BUCKETS, DIM)
    torch.nn.init.normal_(emb.weight, std=0.01)
    mlp = torch.nn.Sequential(torch.nn.Linear(5 * DIM + tiny_prose.SHAPES, HIDDEN), torch.nn.ReLU(),
                              torch.nn.Linear(HIDDEN, 1))
    opt = torch.optim.Adam([*emb.parameters(), *mlp.parameters()], lr=3e-3)
    n = len(y)
    for epoch in range(epochs):
        order = torch.randperm(n)
        total = 0.0
        for lo in range(0, n, 2048):
            b = order[lo:lo + 2048]
            x = torch.cat([emb(ids[b]).reshape(len(b), -1), shapes[b]], dim=1)
            loss = torch.nn.functional.mse_loss(mlp(x).squeeze(1), y[b])
            opt.zero_grad()
            loss.backward()
            opt.step()
            total += loss.item() * len(b)
        print(f"epoch {epoch + 1}: mse {total / n:.4f} over {n} words", flush=True)
    tiny_prose.MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(tiny_prose.MODEL_PATH,
                        emb=emb.weight.detach().numpy().astype("float16"),
                        w1=mlp[0].weight.detach().numpy().T.astype("float16"), b1=mlp[0].bias.detach().numpy(),
                        w2=mlp[2].weight.detach().numpy().T.astype("float16"), b2=mlp[2].bias.detach().numpy())
    tiny_prose._weights.cache_clear()
    print("saved", tiny_prose.MODEL_PATH, f"{tiny_prose.MODEL_PATH.stat().st_size / 1e6:.2f} MB")
    return agreement(heldout)


def _dropped(text, scores):
    words = [{"start": m.start(), "end": m.end(), "text": m.group(), "score": s}
             for m, s in zip(lm_pruner._WORD.finditer(text), scores)]
    risky = lm_pruner._risky_word_mask(text, words)
    droppable = [i for i in range(len(words)) if not risky[i]]
    k = min(round(lm_pruner.LEVELS["light"] * len(words)), len(droppable))
    return set(sorted(droppable, key=lambda i: (words[i]["score"], i))[:k])


def agreement(rows):
    """Share of LLMLingua-2's dropped words (light) that the tiny scorer also drops."""
    same = total = 0
    seconds = 0.0
    for r in rows:
        start = time.perf_counter()
        student = [s for _, _, s in tiny_prose.predict(r["text"])]
        seconds += time.perf_counter() - start
        a, b = _dropped(r["text"], r["scores"]), _dropped(r["text"], student)
        same += len(a & b)
        total += len(a)
    out = {"heldout_prompts": len(rows), "dropped_words_agreement": round(100 * same / max(total, 1), 1),
           "ms_per_prompt": round(1000 * seconds / max(len(rows), 1), 2)}
    print(out)
    return out


def tiny_auto(text):
    return lm_pruner.prune(text, "light", improved.rule_spans(text), keep_risky=True,
                           scorer=tiny_prose.scorer)["compressed"]


def evaluate():
    rows = prose_eval.load_split("test")
    prompts = [r["prompt"] for r in rows]
    variants = {"original": prompts, "tiny_prose": [tiny_auto(p) for p in prompts]}
    cache = json.loads(prose_eval.ANSWERS.read_text())
    prose_eval.generate(variants["tiny_prose"], cache, prose_eval.ANSWERS, label="tiny_prose")
    result = prose_eval.score(rows, variants, cache)
    _, heldout = load_labels()
    result["meta"] = {"experiment": "tiny prompt scorer (imitates LLMLingua-2), shipped combination",
                      "n": len(rows), "answer_model": prose_eval.MODEL, "teacher_agreement": agreement(heldout)}
    path = ROOT / "results" / f"prose_ifeval_tiny_n{len(rows)}.json"
    path.write_text(json.dumps(result, indent=2))
    prose_eval.print_table(result)
    print("Saved", path)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", action="store_true")
    ap.add_argument("--train", action="store_true")
    ap.add_argument("--evaluate", action="store_true")
    args = ap.parse_args()
    if args.label:
        label()
    if args.train:
        train()
    if args.evaluate:
        evaluate()
