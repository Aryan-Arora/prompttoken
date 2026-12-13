# A small model for everyday prompts (2026-12-12)

**Question:** typed prompts save about 16% on the Mac (LLMLingua-2, which passed our test) but only
about 1% on the website, because LLMLingua-2 is a 700 MB model that needs torch, which does not fit
on Vercel. Can a small model close that gap without paying for a server?

## Option A, built and tested: a 1 MB model that imitates LLMLingua-2: failed

`backend/app/tiny_prose.py`: hashed word features and a small two-layer network, numpy only, about
1 ms per prompt, 1 MB. Trained to predict LLMLingua-2's keep score for each word on 3,924 prompts
(nvidia/HelpSteer, CC-BY-4.0, and the IFEval development half). Pass mark written before the test.

| On the IFEval held-out half (n=271) | Tokens saved | Instructions followed | Retained [95% CI] | Verdict |
|---|---|---|---|---|
| Uncompressed | 0% | 49.1% | 100% | |
| LLMLingua-2 (shipped on the Mac) | 16.5% | 49.1% | 100% [91.3, 110.3] | passed |
| Tiny imitation | 16.5% | 45.5% | 92.8% [85.2, 101.4] | **failed** |

It drops the same words as LLMLingua-2 75% of the time (a stopword list: 51%), and the other 25% cost
instruction following. Not shipped. Trying again needs fresh test prompts, since the held-out half
has now been used.

## Option B, measured: host LLMLingua-2 itself on a small server

Measured on this Mac's CPU with 2 threads (a cloud vCPU is usually 2–3 times slower):

| | Measured | Expect on a 2-vCPU server |
|---|---|---|
| Model load | 2.4 s, once at start | a few seconds |
| Memory | about 0.9 GB | 1–2 GB with headroom |
| Typed prompt, about 33 words | 36 ms (95th percentile 50 ms) | about 0.1 s |
| Long prompt, 300–400 words | 264 ms (max 316 ms) | about 0.5–0.8 s |

So one always-on machine with 2 vCPUs and 2 GB of memory handles a few requests a second, far beyond
current traffic. That kind of machine is commonly priced around \$10–30 a month; check current prices.
A GPU is not needed. The website would call it for the `lm` route and fall back to today's rule
cleanup if it is down.

**Your decision:** whether 16% fewer tokens on typed prompts is worth that monthly cost now. Typed
prompts are the smallest saving Toksnip offers; logs (up to 94%) and documents with a question
(13–48%) already work on the website without it. My recommendation: wait until real users ask for
better savings on typed prompts, then host Option B. Nothing has been bought.

## Option C, not tried: a smaller transformer student

Fine-tune a small multilingual model (about 20–60M parameters) on LLMLingua-2's labels and export it to
ONNX (roughly 25–70 MB with int8 weights). It might fit on Vercel with `onnxruntime`, but it needs its
own held-out test, and Vercel's 250 MB function limit with the current dependencies would need
checking first.

**Update 2026-12-13:** the hosting side is built and switched off: see `docs/hosted-ml.md`. Turning it on
needs a server and two variables in Vercel.
