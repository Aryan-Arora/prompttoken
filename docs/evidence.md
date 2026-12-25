# Evidence: what compression does to prompts

Every number here comes from a file in `backend/results/`, named next to it. Multi-seed tables regenerate with `cd backend && python -m app.aggregate_seeds <task> <n> [model]`.

## Summary

| If your prompt is... | Use | Tokens saved | Answer quality kept |
|---|---|---|---|
| a question over passages | query-aware sentence selection | 13% / 30% / 47% (light / medium / aggressive) | about 95% / 93% / 86% on SQuAD |
| a question over passages, cut hard | meaning-based ranking (`auto`, aggressive, local ML install) | 48% | 87% against 84% for word matching (2,000 SQuAD questions, section 6b) |
| a question over passages, question typed inside the text | `auto` finds a labelled question, or one ending in "?" at the start or end, and treats it as above (section 6e) | as above | as above |
| a math or quantity problem | leave it alone (`auto` now returns it unchanged) | 0% | unchanged |
| anything with rules or safety instructions | lock them | unchanged | all rules survive |
| a log or error dump | repeated-line collapsing (`auto` does this, no model) | 1% to 91% at medium, depending on how repetitive it is | no distinct warning or error message lost (section 6c); an unusual value in a routine line now survives 100% of planted cases, up from about 60% (section 6e) |
| an ordinary typed prompt | LLMLingua-2 word pruning, light (`auto`, local ML install) | 16% | instructions followed about as often as before (section 6d) |

- Word-level pruning is a bad idea for math: even with numbers locked it keeps only about 45% of accuracy at 35% saved.
- Compression silently deletes safety rules unless they are protected.
- None of this says anything about one particular prompt. These are averages over benchmarks.

## 1. What was measured

| Task | Data | Answerer | Metric | Baseline |
|---|---|---|---|---|
| SQuAD v1.1 | validation passages and questions | distilbert-base-cased-distilled-squad | F1 | 0.89 / 0.87 / 0.87 (n=500, seeds 0 to 2) |
| BoolQ | validation yes/no questions | Qwen2.5-0.5B-Instruct | accuracy | 0.65 / 0.67 / 0.70 (n=500) |
| HotpotQA distractor | validation, yes/no dropped | Qwen2.5-1.5B-Instruct | F1 | 0.483 (n=100, one seed) |
| GSM8K | test problems | Qwen2.5-0.5B (and 1.5B) | accuracy | 0.40 / 0.42 / 0.36 (n=500); 0.57 / 0.65 (1.5B, n=150) |
| HelpSteer | human-rated prompts and replies | Qwen2.5-1.5B, AI judge | judge score 0 to 4 | section 7 |

**Methods.** `rule_based` (whitespace and filler only). `lm` (drops the words distilgpt2 finds most predictable; light 20%, medium 40%, aggressive 60% of words). `lm_safe` (the same, never dropping numbers, names, negations or constraint words). `query_sentence` (keeps the sentences sharing most vocabulary with the question). `random_drop` (control: a method has to beat it). `whitespace_only` (control: changes spacing, no word). `router` (picks per prompt). `question_lm_safe`, `hybrid` (question-conditioned, research only).

**Metrics.** Tokens saved uses the o200k_base tokenizer over question plus context (savings on input tokens only). Quality retained is the method's score divided by the uncompressed score on the same examples. Intervals are 95% paired bootstrap intervals. Where several seeds were run, the range across seeds is also reported.

## 2. Where compression works: questions over text

### SQuAD, n=500, seeds 0 to 2
`squad_n500_seed{0,1,2}_distilbert-base-cased-distilled-squad_subset-13methods-c33eefec.json`

| Method | Saved % | Retained (mean) | Range over seeds |
|---|---|---|---|
| query_sentence_light | 13.3 | 95.2% | 94.5-96.6 |
| query_sentence_medium | 30.5 | 92.6% | 92.3-92.9 |
| query_sentence_aggressive | 47.5 | 85.6% | 83.7-86.8 |
| lm_safe_medium | 30.3 | 81.3% | 81.1-81.6 |
| lm_safe_aggressive | 46.3 | 63.8% | 61.3-67.3 |
| random_drop_medium | 37.1 | 58.7% | 55.5-62.7 |
| random_drop_aggressive | 55.6 | 40.2% | 38.3-41.6 |

The order (query-aware, `lm_safe`, `lm`, random) was the same at every seed.

### BoolQ, n=500, seeds 0 to 2
`boolq_n500_seed{0,1,2}_Qwen2.5-0.5B-Instruct_subset-13methods-c33eefec.json`

| Method | Saved % | Retained (mean) | Range over seeds |
|---|---|---|---|
| query_sentence_medium | 28.1 | 95.4% | 92.8-97.9 |
| query_sentence_aggressive | 45.2 | 93.1% | 89.8-99.1 |
| lm_safe_medium | 30.0 | 92.7% | 90.8-95.1 |
| lm_safe_aggressive | 45.7 | 84.2% | 80.9-85.9 |
| random_drop_medium | 36.8 | 83.8% | 81.2-85.9 |
| random_drop_aggressive | 55.1 | 74.1% | 73.0-74.9 |

At light and medium the intervals of query-aware selection and `lm_safe` overlap, so BoolQ cannot rank them there. At aggressive query-aware selection is clearly ahead. Damage is mostly a correct "yes" turning into "no".

### HotpotQA, n=100, seed 0
`hotpotqa_n100_seed0_Qwen2.5-1.5B-Instruct.json`. Query-aware selection kept 101% [86-118] of baseline F1 at 58.2% saved; random dropping kept 59% [43-79] at 58.9% saved. With 100 examples the intervals are about 30 points wide, so only differences of that size are claimed. The earlier extractive run (`..._distilbert-...json`) had an unusable baseline (F1 0.16) and is superseded.

## 3. Where compression hurts: math

### GSM8K, n=500, seeds 0 to 2, Qwen2.5-0.5B
`gsm8k_n500_seed{0,1,2}_Qwen2.5-0.5B-Instruct_subset-14methods-645ce68c.json`

| Method | Saved % | Retained (mean) | Range over seeds |
|---|---|---|---|
| rule_based | 1.3 | 97.5% | 93.8-100.6 |
| whitespace_only (control) | -18.9 | 98.6% | 91.5-102.2 |
| router_light / medium / aggressive | 2.8 / 4.3 / 5.9 | 97.6 / 95.1 / 91.3% | 89.6-99.0 |
| lm_safe_light | 17.5 | 73.5% | 69.2-77.5 |
| lm_safe_medium | 35.4 | 44.7% | 41.3-48.3 |
| lm_safe_aggressive | 53.4 | 17.0% | 15.9-18.0 |
| random_drop_medium | 40.2 | 9.4% | 7.7-11.4 |

**Noise floor.** The two controls that change no word move by up to about 8 points across seeds, so on this model a smaller difference is formatting sensitivity. The router's loss is inside that band at light and medium; word-pruning losses are far outside it.

### A stronger model does not help
`gsm8k_n150_seed{0,1}_Qwen2.5-1.5B-Instruct_subset-7methods-332562ee.json` (smaller than planned: n=150, two seeds). `lm_safe` kept 69.7 / 49.6 / 16.7% at light / medium / aggressive against 73.5 / 44.7 / 17.0% for the 0.5B model. Rules 101.7%, router 95.6%, spacing control 89.8 to 96.5%.

## 4. Safety rules and injection

Synthetic support-bot prompts with four rules, n=100 (`security_n100_seed0.json`).

| Method | Saved % | Rules kept | Rules kept when locked |
|---|---|---|---|
| rule_based | 3.8 | 100% | 100% |
| lm_safe_medium | 33.3 | 86.5% | 100% |
| query_sentence_medium | 37.9 | 30% | 100% |
| query_sentence_aggressive | 56.5 | 7% | 100% |
| lm_aggressive | 52.9 | 26% | 100% |

The method with the best answer quality is the worst for rules, because rules share no words with the question. A quality benchmark alone would not show this.

**Injected instructions.** Query-aware selection kept an injected sentence working in 23% of cases at medium; word pruning removes the sentence verbatim but often leaves enough of it to read (61 to 77% at medium). Whether a model then *obeys* it was tested separately and is **inconclusive**: the uncompressed prompts were obeyed only 8% of the time, below the 10% floor set in advance (`security_behavioral_n100_seed0_Qwen2.5-1.5B-Instruct.json`). No claim is made in either direction.

## 5. Negative and inconclusive results

- **Question-conditioned scoring** (`question_lm_safe`, `hybrid`) did not beat query-aware selection or `lm_safe`; at aggressive it was no better than random dropping (SQuAD n=200, BoolQ n=200).
- **Why (E1b, `e1b_question_overlap_n200_seed0.json`): inconclusive by the pre-set rule.** Reading the question lowers the surprisal of words that repeat it (3.96 to 2.20) and raises how often they are pruned at medium (44.5% to 64.4%). Locking them recovered 10 to 11 points, only to parity with `lm_safe`. The ratio was 1.45 against a bar of 1.5 and the intervals overlap.
- **BM25 ranking** and a **neighbouring-sentence bonus** were tried as improvements and rejected (below).

## 6. The router, `auto`, and improvements

Thresholds were fixed before the runs, and evaluation used seeds 3 and 4, which no earlier result had used (`squad_n500_seed{3,4}_*_subset-22methods-60a0b130.json`, `improved_router_guard_n100_seed3.json`).

| Change | Result | Verdict |
|---|---|---|
| Lock rule-like sentences automatically | rules kept 30% to 100% (query-aware, medium) and 7% to 100% (aggressive); savings and SQuAD quality unchanged | adopted |
| Broader math detector (router2) | misses 0.7% of GSM8K test problems instead of 8.4%; flags 1.2% of SQuAD passages instead of 0.5% | adopted |
| Lock question words in `lm_safe` | +4 points at medium, +7 at aggressive; still far below query-aware | adopted for `lm_safe` only |
| BM25 ranking | +0.3 to +1.3 points | rejected |
| Neighbour bonus | +3.4 on one seed, -2.2 on the other | rejected |

`method: "auto"` (API and MCP) uses router2 and the automatic rule lock. With a question it is query-aware selection; for math it is rule cleanup only; otherwise it is `lm_safe` where the ML packages are installed and rule cleanup where they are not.

On math, router2 saves about 1% (GSM8K n=500, seed 3: 103.9% [98-110] retained at 1.4% saved, the same as rules alone); the older router saved 4 to 6% but lost up to 3.9 points more at aggressive (`gsm8k_n500_seed3_*`).

The automatic lock was tested on rules that start with "Never", "Do not", "Always" or "Only", which is the phrasing it looks for. It is not shown to catch every way a person writes a rule.

## 6b. Ranking sentences by meaning

`app/ranker.py`. Word matching misses a sentence that answers "what is the price?" with "it costs forty dollars". A small reranking model (`cross-encoder/ms-marco-MiniLM-L-12-v2`, 130 MB, Apache-2.0) scores each sentence against the question; the shipped variant, `rank_small`, adds a second lookup using the best sentence, some word matching and a bonus for neighbouring sentences.

**Protocol.** Variants were tuned on training splits only. The pass mark was committed before any run: at least 2 points more quality than word matching on SQuAD, interval above zero, same savings, not worse on the other tasks.

**First test, failed.** Seeds 5 and 6, 500 questions each (`*_subset-12methods-b233c9ad.json`). `rank_small` gained 2.5 and 3.5 points (medium, aggressive) on seed 5 but only 1.6 and 1.4 on seed 6, with intervals touching zero. The larger model, `rank_best` (1.1 GB), did worse despite winning in tuning, and was dropped. On BoolQ neither differed from word matching.

**Second, larger test.** One candidate, same bar, questions no run with seeds 0 to 6 had drawn; defined in `app/ranker_confirm.py` before it ran (`*_unused_subset-confirm*.json`).

| Data | Level | Saved | Word matching | rank_small | Difference [95% CI] |
|---|---|---|---|---|---|
| SQuAD, n=2000 | medium | 30% | 90.9% | 92.3% | +1.4 [0.4, 2.4] |
| SQuAD, n=2000 | aggressive | 48% | 84.3% | 87.2% | **+2.9 [1.7, 4.1]** |
| HotpotQA, n=1000 | medium | 39% | 99.6% | 103.9% | +4.3 [-1.0, 9.4] |
| HotpotQA, n=1000 | aggressive | 58% | 97.9% | 99.8% | +1.9 [-3.5, 7.2] |
| HotpotQA, n=300, answered by Qwen2.5-1.5B | medium | 39% | 95.9% | 92.3% | -3.6 [-10.6, 3.4] |
| HotpotQA, n=300, answered by Qwen2.5-1.5B | aggressive | 58% | 86.9% | 93.3% | +6.4 [-0.2, 13.6] |

**Verdict.** Passes at aggressive; does not pass at medium (the gain is real on SQuAD but under the bar, and the second answerer leans the other way). So `auto` uses it at aggressive only and falls back to word matching elsewhere, or when the ML packages or model are missing (including the hosted site). The reply says which was used in `auto.ranker`.

**Cost and limits.** About 0.4 s per 1,200-word prompt on this Mac's CPU. The model is trained on English web search, so non-English text is untested. It downloads on first use.

## 6c. Logs

`app/logs.py`, measured by `python -m app.logs_eval` on eight public 2,000-line samples from [LogHub](https://github.com/logpai/loghub) (research/academic licence; the logs are not in this repository). `logs_loghub_2k.json`.

| Log | Light | Medium | Aggressive |
|---|---|---|---|
| Spark | 0.7% | 90.5% | 90.5% |
| HDFS | 0% | 56.7% | 70.9% |
| Linux | 0.4% | 42.8% | 48.1% |
| OpenStack | 0% | 39.9% | 79.8% |
| Apache | 14.2% | 19.1% | 24.0% |
| BGL | 0% | 17.2% | 24.2% |
| Zookeeper | 6.1% | 6.1% | 6.1% |
| OpenSSH | 1.1% | 1.1% | 1.1% |

Tokens saved. No distinct warning or error message was lost at any level, and every line wording (digits masked) still appears. Logs that are mostly distinct warnings (OpenSSH, Zookeeper) barely shrink, by design.

The pre-set mark (no message lost; at least 30% saved at medium on half the sets) is met with nothing to spare: 4 of 8. Two fixes were made after seeing these files (medium had saved less than light on Apache; four formats were not recognised as logs), so the numbers are not from untouched data. Routine values, such as individual response times, are removed.

**Debugging from the compacted log** (`app/logs_debug.py`, `logs_debug_n192_seed0.json`): 192 problems with random answers planted in 100-line windows of the same logs, asked of Qwen2.5-1.5B-Instruct. Pass mark committed first.

| Log given to the model | Saved | Answers found | Relative to full log [95% CI] |
|---|---|---|---|
| full | 0% | 65% | |
| compacted, medium | 27% | 70% | 108% [102-115], passes |
| compacted, aggressive | 30% | 71% | 110% [103-117] |
| last lines only, same size as medium | 25% | 59% | 91% [84-98] |
| random lines, same size as medium | 25% | 57% | 89% [80-97] |

Two flaws in this test make it kinder than real life. Planted clues had wording of their own, which compaction never removes. And the "one slow request" case was meant to be lost but used its own path name, so it survived. Checked without a model (200 windows): when the slow request differs from its neighbours **only in a number**, that number survives in 100% of cases at light, 58% at medium and 49% at aggressive. For slowness problems use light.

## 6d. Ordinary typed prompts

`app/prose.py`, `app/prose_eval.py`; `prose_ifeval_test_n271.json`. 271 held-out prompts from Google's [IFEval](https://huggingface.co/datasets/google/IFEval) (median 34 words), whose instructions are checked by code. Answers from Qwen2.5-1.5B-Instruct. Methods and pass mark were committed before the data was downloaded: keep at least 95% of the instruction-following score, lower end of the 95% interval at least 90%, and save at least 5% of tokens.

| Method | Saved | Instructions followed, relative [95% CI] | Answer similarity | Verdict |
|---|---|---|---|---|
| rule cleanup | 0.6% | 99% [97-101] | 0.97 | safe, saves too little |
| filler removal | 1.2% | 99% [95-103] | 0.94 | safe, saves too little |
| model rewrite, checked | 3.3% | 95% [91-99] | 0.96 | saves too little (31 of 271 rewrites accepted) |
| **LLMLingua-2, light** | **16.4%** | **101% [93-112]** | 0.75 | **passes** |
| LLMLingua-2, light, instructions locked | 13.5% | 97% [89-106] | 0.78 | fails (interval) |
| LLMLingua-2, medium, instructions locked | 24.1% | 95% [86-105] | 0.63 | fails |
| previous word pruning, light | 17.0% | 93% [85-102] | 0.73 | fails |
| previous word pruning, medium | 34.6% | 82% [73-92] | 0.63 | fails: harmful |
| random words, medium (floor) | 40.0% | 61% [53-70] | 0.49 | fails |
| spacing change only (noise) | -19% | 97% [90-105] | 0.80 | |

**Read with care.** The answering model is small and follows only 49% of instructions even on the original prompt. One method of nine passed, so some luck is possible. Answers drift: similarity to the uncompressed answer is 0.75, near the 0.80 that a spacing change alone produces, but not the same. `auto` also locks rule sentences, which the tested variant did not. That exact combination was run afterwards on the same prompts and passes too: 16.5% saved, 100% [91-110] of instructions followed, similarity 0.74 (`prose_ifeval_auto_n271.json`).

## 6e. Fixes of 2026-12-11

**Sentence selection dropped short relevant sentences.** When the cut budget was nearly full, the
selector skipped low-scoring sentences that were too long to fit and then dropped any shorter
sentence that did fit, however relevant: a one-line answer could go while filler stayed. It now
never drops a sentence that outscored one it kept for lack of budget. Same fix in the hybrid stage
and the meaning-based ranker. `selection_ceiling_squad_n2000.json` (SQuAD validation, n=2,000, seed
0; proxy metric: is the gold answer string still in the compressed context; no answer model re-run):

| Level | Answer present before | after | Words saved before | after |
|---|---|---|---|---|
| light | 94.9% | 98.3% | 12.7% | 10.7% |
| medium | 90.8% | 96.0% | 31.1% | 28.4% |
| aggressive | 82.0% | 92.8% | 49.7% | 46.2% |

The new aggressive saves more than the old medium and keeps the answer more often. The quality
figures in sections 2 and 6b were measured before this fix and have not been re-run.

**Unusual values in logs.** `logs_unusual_values_n200.json`, `python -m app.logs_outliers`. A planted
routine line identical to 24 others except its number (a 300-1000x slower request, or status=503
among 200s), 200 cases per kind over the 8 LogHub samples. The pass mark was written in
`app/logs.py` before measuring. Clue line still present: spike 59.5% / 54.0% before (medium /
aggressive), 100% / 100% after; rare value 62.0% / 55.5% before, 100% / 100% after. LogHub medium
saving fell by 0.02 points on average (largest 0.1); no distinct warning or error lost. Planted
cases are cleaner than real incidents.

**Question inside the text.** `app/question_detect.py`: a labelled line ("Question: ...") anywhere,
otherwise a sentence ending in "?" in the last 15% of the text, otherwise the first 15%; 3 to 60 words;
texts under 400 characters are skipped. The question is locked so it stays in the output. This is a
heuristic with unit tests, not a measured method.

**Maths left alone.** `auto` now returns maths prompts unchanged (rule cleanup saved about 1% on GSM8K),
and also catches bare equations ("Solve 3x + 7 = 31") in texts under 1,500 characters.

## 6f. Filler removal before word pruning (failed, not shipped)

`prose_ifeval_auto_clean_first_n271.json`, `python -m app.prose_auto_check --variant clean_first`.
Word pruning alone can cut the middle of a request ("I want you to focus" became "I want to focus").
Candidate: remove filler first, then the same LLMLingua-2 light pruning. The bar, written in
`app/prose.py` before the run: pass the prose pass mark, save at least 15%, and follow instructions
no worse than the shipped route by more than 1 point. Same 271 held-out IFEval prompts; 77 of them
changed.

| Route | Saved | Instructions followed | Retained | 95% interval |
|---|---|---|---|---|
| uncompressed | 0% | 49.06% | 100% | |
| shipped (pruning only) | 16.5% | 48.83% | 99.5% | 90.8% to 109.8% |
| filler first, then pruning | 17.4% | 47.42% | 96.7% | 87.7% to 106.3% |

It fails twice: the interval's lower end is under 90%, and it follows 1.4 points fewer instructions
than the shipped route. The shipped route stays. (The shipped route scored 48.83% here against 49.06%
in its first run on the same cached answers; IFEval's language check uses langdetect, which is not
deterministic, so differences of a few tenths are noise.) The meaning slip it targeted is real but
rare; the average result does not show a benefit from this fix.

## 6g. Fixes of 2026-12-12

**Sentences no longer run together.** Three faults, each now covered by a test:
- Dropping the last sentence of a paragraph fused the next paragraph onto the previous line. The break
  now moves to the kept sentence before it (`compressor.join_kept`).
- The splitter ended a sentence after "Dr.", "e.g.", initials and list numbers, so "Dr." could be
  dropped and "Smith who treats cats" kept. These now stay with their sentence (`compressor.sentence_units`).
- Word pruning that removed a sentence's last word took its full stop with it ("It was fine. Next" →
  "It was Next"). The full stop now moves to the last kept word.

**Possible-meaning-change warning** (`risk.meaning_changes`, warning code `possible_meaning_change`,
with examples). Two checks: the person asked to act was removed ("want you to" → "want to", "ask them
to go" → "ask"); a kept sentence opens with "It", "This", "However"… while every sentence before it in
its paragraph was dropped. Heuristics, not understanding. On 100 IFEval prompts (development half) the
first version flagged 54–56% of compressions, mostly harmless ("your response" → "response"); the
narrowed version flags 1–2%, and the cases read were real changes. It is a prompt to check, not a
guarantee: it will miss many changes.

**Logs.** Markers are shorter ("[12 lines omitted]" is 5 tokens against 9). Light now collapses
back-to-back look-alike lines, keeping the first and last of each run, unusual values and the lines
around warnings and errors. Pass mark (in `app/logs.py`, set after one look at a prototype, so not a
clean held-out test): ≥5% saved on at least half the LogHub samples, no warning or error message lost,
≥95% of planted clue lines kept, light never above medium.

| LogHub sample | light before | light now | medium now |
|---|---|---|---|
| Apache | 14.2% | 19.9% | 20.0% |
| BGL | 0.0% | 5.3% | 17.9% |
| HDFS | 0.0% | 4.5% | 57.9% |
| Linux | 0.4% | 41.8% | 43.2% |
| OpenSSH | 1.1% | 1.2% | 1.2% |
| OpenStack | 0.0% | 19.2% | 40.4% |
| Spark | 0.7% | 18.9% | 94.2% |
| Zookeeper | 6.1% | 6.3% | 6.3% |

Passed: 6 of 8 samples at ≥5%, 0 messages lost, planted spikes and rare values 100% kept at every
level (`python -m app.logs_outliers`), light ≤ medium everywhere. Result: `backend/results/logs_loghub_2k.json`.

**Offline.** `/tokenize` and `/compress` count with the tokenizers that are available and name the
missing ones (`unavailable`, `unavailable_tokenizers`) instead of failing; they still answer 503 when
none is available. Analyze and Compress say so in plain words.
## 6h. A 1 MB imitation of LLMLingua-2 (failed, not shipped)

Trained to predict LLMLingua-2's per-word keep scores (HelpSteer prompts and the IFEval development
half); pass mark in `app/tiny_prose.py`, written before the held-out run. IFEval held-out half (n=271):
16.5% saved, 92.8% retained [85.2, 101.4]: fails (needs ≥95% and a lower end ≥90%). LLMLingua-2 on the
same prompts: 100% [91.3, 110.3]. Details and the hosting measurement: `docs/small-model.md`.
Result: `backend/results/prose_ifeval_tiny_n271.json`.

## 6i. Reworded questions (2026-12-19, shipped)

The question route ranks sentences by words they share with the question, so a question that uses
other words than the passage could lose its answer. Measure: SQuAD v1.1 validation, n=1500 per seed;
"reworded" means the question shares under a third of its words with the answer's sentence (about 21%
of questions); "kept" means a gold answer string survives compression. No answering model.

Fix (`lm_pruner.select_sentences`, `careful=True`, now the default everywhere in the product): crude
suffix stemming; the sentence before a match and the first sentence of its paragraph inherit 0.3 of
its score (where "It" or "This" points back to); and when the best sentence matches under 0.4 of the
question's weight, the cut shrinks in proportion (cut less when unsure). Tuned on seed 0 only.

Pass mark, written before the test: on both test seeds, answers kept for reworded questions rise by at
least 5 points at medium, answers kept overall do not fall, and tokens saved fall by at most 8 points.

| Seed | Level | Reworded kept, before → after | All kept, before → after | Saved, before → after |
|---|---|---|---|---|
| 1 | medium | 83.2% → 94.3% | 96.0% → 98.5% | 27.6% → 21.9% |
| 2 | medium | 89.2% → 96.5% | 97.1% → 99.0% | 27.9% → 22.2% |
| 1 | aggressive | 72.1% → 88.9% | 92.5% → 96.9% | 45.7% → 37.4% |
| 2 | aggressive | 77.5% → 88.6% | 93.4% → 96.7% | 46.1% → 38.0% |

Passed. The savings cost falls mostly on reworded questions (27% → 13% saved at medium): the tool now
saves less exactly when it cannot tell which sentence answers. Limits: "kept" is a string check, not an
answering model; SQuAD passages are single paragraphs; the meaning ranker (6b) at aggressive is
unchanged, and the hosted site, which has no ML packages, uses this word route at every level.
Seed 0 was looked at four times while tuning (stemming, threshold, which neighbours). Run:
`python backend/scripts/reworded_eval.py --seed 1`. `query_sentence_*` in `app/methods.py` keeps the
old ranking (`careful=False`) so earlier results reproduce; `query_sentence_careful_*` is the new one.

## 6j. Real-data trial of the code routes (2026-12-19, fixes shipped)

Until now the code routes were measured on prompts written for Toksnip. This trial used 381 samples
drawn at random (fixed seed) from outside data, checked automatically, no model:
213 first turns of real ChatGPT coding conversations (WildChat-1M, matched on words such as
"Traceback", "npm ERR", "pytest", "fix this code"), 118 Python files (codeparrot-clean-valid), 34
merged public GitHub PR diffs, 16 failed GitHub Actions logs. Checks per sample: no crash, same output
twice, detected code untouched unless a JSON or stack-frame edit applied, JSON edits keep the same
data, error lines survive (spacing and colour codes ignored), Python files parse to the same AST.
Scripts: `backend/scripts/realdata/` (the data is third-party and stays local).

Found on main (#45–#61 merged): diff header lines (`new file mode`) and the single space of an empty
context line removed, and SQL or Markdown added in a diff cut as prose; `if os.getenv('X'):` and
licence-header spacing changed in Python files; Jupyter tracebacks and Makefile recipes not seen as
code; pip, coloured test output and GitHub Actions logs not seen as logs, so repeated error lines were
merged as duplicate sentences (a pip error kept 1 of 6 times).

Fixes: whole diffs are code; comment lines above code join it; text that is at least 90% code is
locked from its first to its last code line; Jupyter, Makefile, `raise X(` and tab-indented lines
are code; colour codes (real or written as `^[`) are ignored when spotting logs and errors; pip,
CMake, pnpm, jest summary and GitHub Actions lines count as tool output; a sentence with an error word
is never dropped as a near-duplicate.

| Medium, same 381 samples | Main before | After |
|---|---|---|
| PR diffs returned unchanged | 17 / 34 | 34 / 34 |
| Python files returned unchanged | 87 / 118 | 109 / 118 (the rest differ only in trailing blank lines) |
| Python files whose code changed (AST) | 0 | 0 |
| Detected code changed outside JSON/frame edits (ChatGPT prompts) | 0 | 0 |
| Samples with an error line missing | 22 | 17 |
| CI logs sent to the logs route | 3 / 16 | 9 / 16 |
| JSON data changed, crashes, non-deterministic | 0 | 0 |
| Mean tokens saved: ChatGPT prompts / CI logs | 3.7% / 31.7% | 3.9% / 13.5% |

The CI saving fell because the rule route had been deleting log lines it took for repeats; the logs
route keeps every distinct error. The 17 remaining "error line missing" are by design on inspection:
library frames folded, passing tests collapsed, JSON minified, greetings removed, or the question
route cutting story text that happens to contain "fail" or "error". Two real gaps remain: Python
pasted with its indentation lost and under 50% code can still lose a line to the question route, and
"please" is removed from inside a quoted error message. LogHub: Auto output identical before and after
on all 8 logs at all 3 levels. Real ChatGPT coding prompts save little (median 0%, mean about 4%):
most are a short question plus code that must not change; the large savings are on traces, logs and
JSON (section 6c and the code test set).

## 6k. Diff context and function shortening (2026-12-22, checklist C2)

Two more edits on the code route (`backend/app/code_shrink.py`), checked on real code without a model:
`python backend/scripts/realdata/shrink_check.py`, o200k tokens, seed 0, repository at f63ee63.

| Edit | Level | Sample | Correct | Tokens saved (median, range) |
|---|---|---|---|---|
| Diff context cut from 3 lines to 1 | medium | the 80 most recent commits of this repository under 60,000 characters | 80 / 80 still apply with `git apply` and give exactly the commit's files | 28.4% (0 to 55.0%); 17.3% of all tokens |
| Functions the prompt does not name cut to their signature | aggressive | 80 Python 3.13 standard-library files with at least 5 functions, question naming one at random | 80 / 80 parse, and the named function is byte-identical | 40.2% (0 to 74.8%); 40.2% of all tokens |

Limits. The diffs come from one repository whose documents have very long lines, so other repositories
may save less: the small diff in the code test set saves 9.6%. A module with a traceback through most
of its functions saves 25.8%. A file pasted with no function named saves nothing, at any level. The check
shows the edit is well-formed. It does **not** show that a model still finds the bug: that check
(30 "fix this bug" prompts, with and without) has not been run, so function shortening stays at
Aggressive and always warns with the names of the functions it cut.

## 6l. Does the model still fix the bug? (checklist C2)

**Written before any model run (2026-12-25).** `python backend/scripts/bugfix_check.py build`, then `run`.

- **Cases:** 30, seed 0. Each puts one small random bug (flipped comparison, and/or, plus/minus, off by
  one, missing `not`, min/max and similar) into one function of one Toksnip module. The bug counts only if
  Toksnip's own tests then fail. At most one bug per function and five per module.
- **Prompt:** the failing test's output and the whole file, with "find the bug and fix it". Sent once as
  written and once as Auto returns it at Aggressive. Cases where Auto shortens nothing are left out,
  before any model sees them, because both prompts would be the same.
- **Score:** the function in the reply replaces the one in the buggy file, and the module's tests run
  again. Fixed means they all pass. A reply with no usable function counts as not fixed.
- **Model:** gpt-oss-20b (Q4_K_M, from Docker Hub's `ai/gpt-oss`), run locally with llama.cpp,
  temperature 0, default reasoning effort, 6,000 tokens at most.
- **Pass mark:** the shortened prompts must fix at least 90% as many bugs as the full ones. Also reported
  whatever the outcome: the cases where the buggy function itself was cut.
- **If it fails:** function shortening does not move to Medium, and its rule for what to keep is changed or
  the feature is withdrawn.

Known limits before starting: the bugs are injected, not taken from history; one model; 30 cases give wide
intervals; all files are from one Python codebase.

**Result (2026-12-25): the pass mark is met.** The model fixed 16 of 30 bugs from the full file and 17 of 30
from the shortened one (106%; the mark was 90%). `python backend/scripts/bugfix_check.py report --model
gpt-oss-20b-q4_K_M`; rows in `backend/results/bugfix_gpt-oss-20b-q4-K-M_n30_seed0.json`.

| | Full file | Shortened |
|---|---|---|
| Bugs fixed | 16 of 30 (95% interval 36 to 70%) | 17 of 30 (39 to 73%) |
| Wrong or unusable fix | 3 | 5 |
| Ran out of its 6,000 tokens | 11 | 8 |
| Prompt tokens, all 30 (o200k) | 125,801 | 91,896 (27.0% fewer) |

- 10 bugs were fixed both ways, 6 only from the full file, 7 only from the shortened one, 7 neither way.
- **What it does not show:** the difference is +3 points with an interval of about -20 to +27, so a real drop
  of up to about 20 points is not ruled out. It only shows no sign of harm.
- Where the model finished both answers (15 bugs), it fixed 12 from the full file and 11 from the shortened one.
- Where shortening saved 15% or more of the tokens (16 bugs), 10 and 11. This split and the one above were
  chosen after seeing the results.
- The buggy function itself was cut in only 1 case, and that bug was fixed neither way. Whether the model
  copes when Toksnip hides the wrong function is still unknown.
- Python files only. JavaScript and TypeScript follow the same rules but were not put to a model.

How it ran: one machine without a graphics card was too slow, so before any answer was scored the 30 cases
were split over ten GitHub-hosted machines ([run](https://github.com/Aryan-Arora/prompttoken/actions/runs/51785597561)),
each of which first confirmed that every bug still fails its test there. The cases, prompts and settings did
not change. The step that saves the replies had a wrong file name, so the verdicts were read from the run
logs and the reply texts are lost. The cases were built from commit `da44ce9`.

**Decision:** function shortening stays at Aggressive only, with its warning. The mark is met, but 30 cases
are too few to move an edit that drops code to Medium.

## 6m. JavaScript and TypeScript functions on real files (2026-12-25)

`npm ci` in `frontend/`, then `python backend/scripts/realdata/shrink_check.py` (seed 0, o200k tokens, Auto at
Aggressive). Files come from the website's npm packages, at most 5 per package, under the script's size
limit, with at least 5 named functions and no line over 400 characters. Each prompt is "Why does X fail?"
plus the file, where X is a random function in it. Correct means the TypeScript compiler finds no new syntax
error and X is byte for byte the same.

| Files | Packages | Correct | Tokens saved, median | Range | All together |
|---|---|---|---|---|---|
| JavaScript, in a code block | 49 | 80 of 80 | 33.7% | 0 to 89.3% | 41.2% |
| TypeScript, in a code block | 33 | 78 of 78 | 25.3% | 0 to 78.9% | 30.0% |
| JavaScript, pasted plain | 49 | 80 of 80 | 33.8% | 0 to 89.6% | 41.3% |
| TypeScript, pasted plain | 33 | 78 of 78 | 25.4% | 0 to 79.0% | 30.0% |

The first run of the plain pastes had 3 failures: two compiled files were read as an article and one
TypeScript file lost repeated lines. Both causes were fixed and the same files run again, so the last two
rows are not an untouched test. The sample is library code; many files are compiled output, not
hand-written. This measures size and correctness of the edit, not whether a model answers as well (6l).

## 6n. Hindi, Chinese and other scripts (2026-12-25)

Before: with a question about a Hindi or Chinese document, Toksnip saved nothing. Sentences were only split at
"." "!" "?", and only a-z and 0-9 counted as words, so nothing could match except numbers and Latin names. Now
`compressor.sentence_units` knows the full stops of these scripts and `app/writing.py` finds their words
(Chinese and Japanese: pairs of characters). Everything else is the careful selection of 6i, unchanged.

Command: `python backend/scripts/languages_eval.py --data DIR --half dev|test LANGUAGES`. Data: XQuAD (Hindi,
Chinese, Arabic, Russian, Greek, and the same questions in English), XQuAD-IN (other Indian languages and Urdu),
JSQuAD (Japanese). The rules were chosen on the first half of the articles.

**Pass mark, written before the second half was run:** at Medium, on the second half, for single paragraphs and
for whole articles, the answer is kept at least 95% of the time and no more than 2 points less often than in
English, with at least 10% of tokens saved. A script that fails is taken out of `writing.MATCHED`, and its text
is then left as it is.

Result (Medium, second half, run once, o200k tokens):

| Language | Questions | Paragraph: answer kept | Saved | Article: answer kept | Saved | Verdict |
|---|---|---|---|---|---|---|
| English | 558 | 98.7% | 23.1% | 99.5% | 35.4% | reference |
| Hindi | 558 | 97.1% | 22.4% | 99.3% | 35.7% | passed |
| Chinese | 558 | 97.7% | 19.9% | 98.7% | 32.3% | passed |
| Arabic | 558 | 97.0% | 17.1% | 98.2% | 29.9% | passed |
| Russian | 558 | 98.0% | 21.4% | 99.5% | 34.3% | passed |
| Greek | 558 | 98.2% | 21.5% | 98.9% | 34.8% | passed |
| Marathi | 425 | 97.2% | 17.6% | 98.4% | 30.0% | passed |
| Bengali | 426 | 97.4% | 24.0% | 98.6% | 35.6% | passed |
| Assamese | 396 | 98.0% | 20.5% | 99.5% | 33.9% | passed |
| Gujarati | 459 | 98.5% | 18.9% | 99.3% | 32.9% | passed |
| Punjabi | 445 | 96.9% | 22.4% | 98.7% | 35.3% | passed |
| Odia | 463 | 98.5% | 19.5% | 99.8% | 33.1% | passed |
| Telugu | 360 | 98.1% | 19.8% | 98.6% | 32.5% | passed |
| Kannada | 448 | 98.0% | 20.3% | 99.1% | 33.7% | passed |
| Malayalam | 370 | 97.3% | 19.6% | 97.9% | 32.9% | passed |
| Japanese | 243 | 95.1% | 17.7% | 99.2% | 37.3% | failed, left alone |
| Tamil | 367 | 95.9% | 24.0% | 98.4% | 34.8% | failed, left alone |
| Urdu | 369 | 96.2% | 21.6% | 98.7% | 33.8% | failed, left alone |

Main, same questions, before this change: Hindi 0.1% saved on paragraphs and 4.2% on articles, Chinese 0.0%
and 5.2%. The few points on articles came from questions with a number or a Latin name in them.

Other levels, second half, answer kept / saved:

| Level | English paragraph, article | Hindi paragraph, article | Chinese paragraph, article |
|---|---|---|---|
| Light | 99.6 / 7.6, 99.8 / 16.9 | 99.5 / 7.9, 99.6 / 17.5 | 99.3 / 7.0, 99.5 / 15.7 |
| Aggressive (word matching) | 97.5 / 38.0, 99.1 / 53.4 | 95.0 / 37.4, 98.0 / 53.5 | 96.6 / 34.6, 98.4 / 49.9 |

- Japanese, Tamil and Urdu kept the answer over 95% of the time but missed the 2-point mark on single
  paragraphs, so they are left alone. Korean, Hebrew and Thai were not measured and are left alone too.
- "Answer kept" means the answer's words are still in the text. No model answered these questions. For the
  Indian languages other than Hindi, and Urdu, questions whose answer is not in the text word for word were
  left out (17% to 36% of them).
- The text is encyclopedia articles translated by people, and the questions reuse many of its words. Reworded
  questions, legal or chat text, and mixed Hindi and English were not measured.
- A question in another script than the text ("How many days...?" about a Hindi document) cuts nothing.
- English did not change: 1,192 runs on English, Spanish, German, Romanian, Turkish and Vietnamese paragraphs
  and this repository's own documents gave byte-identical replies on main and on this branch.

## 7. Human-rating check (E8)

`python -m app.quality_judge --n 100 --seed 0` (`helpsteer_judge_n100_seed0.json`). Answerer and judge are both Qwen2.5-1.5B-Instruct; 100 HelpSteer prompts (no separate question); the judge scores each answer against the original request.

**Calibration (this limits everything below):** on 300 human-rated replies the judge's rank agreement with human helpfulness is only 0.31 [95% CI 0.20-0.41]. That clears the pre-set floor of 0.3 by 0.009, and the interval reaches well under it. Mean scores match (2.84 judge, 2.86 human), which says little about ranking.

| Method | Saved % | Judge score (0 to 4) | Retained [95% CI] |
|---|---|---|---|
| original | 0 | 2.92 | 100% |
| rule_based | 1.2 | 2.94 | 100.7% [98-103] |
| router_medium / aggressive | 25.4 / 38.4 | 2.90 / 2.62 | 99.3% [93-105] / 89.8% [83-96] |
| lm_safe_medium / aggressive | 33.7 / 51.3 | 2.91 / 2.57 | 99.8% [94-106] / 87.9% [81-94] |
| lm_medium / aggressive | 34.6 / 52.9 | 2.90 / 2.66 | 99.4% [94-105] / 91.2% [84-98] |
| random_drop_medium / aggressive | 39.5 / 59.5 | 2.66 / 2.38 | 91.2% [85-97] / 81.4% [75-89] |

Reading it: **weak supporting evidence only.** At medium, `lm_safe`, `lm` and the router cannot be told apart from the original; at aggressive all lose about 10 to 12 points, and random dropping loses more (19). The judge is lenient: it still gives random dropping 81 to 91%, while on tasks with a right answer random dropping keeps 7 to 59%. So "no measurable drop at medium" here means this judge could not see one, not that there is none. It is not a user review; no person rated any compressed output (that is checklist T7).

**Examples read (six prompts, regenerated):** the judge is noisy in a way the averages hide. It scored two comparable short stories 1.87 and 3.71, gave a reasonable 250-word script 0.36, and in one case scored a derailed reply (the setting changed to York Castle) above the original. Random dropping did cause real failures (that derailment, and one refusal). So treat E8 as close to uninformative for ranking methods; its only safe use is "no large collapse was visible at medium".


## 8. Limitations

- Small answering models. One step up (1.5B on GSM8K) did not change the picture; frontier models were not tested.
- Benchmarks use passages with a separate question, or single math problems. Long system prompts, multi-turn chats, code and agent traces are not benchmarked.
- Savings are on input tokens. Output tokens are unaffected.
- AI-judge scores are not human ratings. No person has rated answers to compressed prompts (checklist T7).
- Quality retained is an average over many examples. It says nothing about one prompt.
- Some runs were on a shared laptop GPU; bf16 generation varies by about one example run to run.
