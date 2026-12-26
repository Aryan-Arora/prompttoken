"""Questions about documents in other languages: is the answer kept, and how much is saved?
(docs/evidence.md, "Hindi, Chinese and other scripts")

Data, cloned next to each other in --data:
  google-deepmind/xquad                             human translations of 1,190 SQuAD questions
  google-research-datasets/indic-gen-bench          the same questions in Indian languages (XQuAD-IN)
  yahoojapan/jglue                                  JSQuAD, written in Japanese (validation split)
Articles are split in two: the first half (dev) was used to choose the rules, the second half (test)
was run once after they were frozen. "one" asks about the paragraph, "long" about all the paragraphs of
its article joined together. "kept" means a gold answer string is in the output, for
questions whose answer is written in the document word for word (translations sometimes reword it); "sentence" means the
whole sentence holding the answer is (only where the data says where the answer is). Tokens: o200k.

    cd backend && python scripts/languages_eval.py --data /path --half dev en hi zh
"""
import argparse
import json
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import compressor, lm_pruner, tokenizers  # noqa: E402

INDIC = ("mr", "bn", "gu", "pa", "or", "as", "ta", "te", "kn", "ml", "ur")


def load(root, lang):
    """[{question, golds, text, start, long, long_start, article}], article numbers in file order."""
    base = json.loads((root / f"google-deepmind/xquad/xquad.{'en' if lang in INDIC else lang}.json").read_text()) \
        if lang != "ja" else json.loads((root / "yahoojapan/jglue/datasets/jsquad-v1.3/valid-v1.3.json").read_text())
    other = {}
    if lang in INDIC:
        path = root / f"google-research-datasets/indic-gen-bench/xquad_in/xquad_{lang}_test.json"
        other = {e["id"]: e for e in json.loads(path.read_text())["examples"]}
    rows = []
    for number, article in enumerate(base["data"]):
        paragraphs = []
        for p in article["paragraphs"]:
            context = next((other[q["id"]]["context"] for q in p["qas"] if q["id"] in other), None) if other else p["context"]
            if context is not None:
                paragraphs.append((context, p["qas"]))
        joined, at = "\n\n".join(c for c, _ in paragraphs), 0
        for context, qas in paragraphs:
            for q in qas:
                e = other.get(q["id"], q) if other else q
                start = e["answers"][0]["answer_start"] if not other else -1
                rows.append({"question": e["question"], "golds": [a["text"] for a in e["answers"]], "text": context,
                             "start": start, "long": joined, "long_start": at + start if start >= 0 else -1,
                             "article": number})
            at += len(context) + 2
    return rows


def measure(job):
    root, lang, half, shape, level = job
    lm_pruner.comparable = lambda text, query: True  # measure languages that are left alone in the product too
    rows = load(Path(root), lang)
    cut = (max(r["article"] for r in rows) + 1) // 2
    rows = [r for r in rows if (r["article"] < cut) == (half == "dev")]
    if lang == "ja":
        rows = rows[::5]  # 3,200 a half; every fifth keeps the size near the others
    kept, whole, saved, sizes = [], [], [], {}
    count = lambda s: sizes[s] if s in sizes else sizes.setdefault(s, tokenizers.tokenize(s, "gpt-4o")["count"])
    for r in rows:
        text, start = (r["text"], r["start"]) if shape == "one" else (r["long"], r["long_start"])
        out = lm_pruner.select_sentences(text, r["question"], level)["compressed"]
        golds = [g for g in r["golds"] if g in text]
        if golds:
            kept.append(any(g in out for g in golds))
        if start >= 0:
            sentence = next(u[2].strip() for u in compressor.sentence_units(text) if u[0] <= start < u[1])
            whole.append(sentence in out)
        saved.append(1 - count(out) / count(text))
    pct = lambda xs: f"{100 * statistics.mean(xs):5.1f}" if xs else "    -"
    return f"{lang:4}{half:5}{shape:5}{level:11} n={len(kept):5}  kept {pct(kept)}  sentence {pct(whole)}  saved {pct(saved)}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("languages", nargs="+")
    ap.add_argument("--data", required=True)
    ap.add_argument("--half", choices=("dev", "test"), default="dev")
    ap.add_argument("--levels", default="medium")
    args = ap.parse_args()
    jobs = [(args.data, lang, args.half, shape, level) for level in args.levels.split(",")
            for lang in args.languages for shape in ("one", "long")]
    with ProcessPoolExecutor() as pool:
        for line in pool.map(measure, jobs):
            print(line, flush=True)


if __name__ == "__main__":
    main()
