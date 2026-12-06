# Evidence: what compression does to prompts

Status: DRAFT in progress (checklist E6). Sections marked PENDING wait for runs that are still going. Every number below comes from a file in `backend/results/`; the file name is given next to it. Tables for multi-seed runs regenerate with `cd backend && python -m app.aggregate_seeds <task> <n>`.

## 1. What was measured

Question: when a prompt is shortened, how much of the answer quality survives, and which methods are safe to use?

**Datasets and answering models**

| Task | Data | Answerer | Metric | Baseline (seed 0) |
|---|---|---|---|---|
| SQuAD v1.1 | validation passages and questions | distilbert-base-cased-distilled-squad (extractive) | F1 | 0.891 at n=500 |
| BoolQ | validation yes/no questions with passages | Qwen2.5-0.5B-Instruct | accuracy | 0.654 at n=500 |
| HotpotQA (distractor) | validation, yes/no questions dropped | Qwen2.5-1.5B-Instruct | F1 | 0.483 at n=100 |
| GSM8K | test word problems | Qwen2.5-0.5B-Instruct, then 1.5B | accuracy | PENDING (E3, E4) |
| HelpSteer | human-rated prompt/response pairs | Qwen2.5-1.5B-Instruct, AI judge | judge score vs human 0 to 4 | PENDING (E8) |

**Methods**

- `rule_based`: whitespace and filler cleanup only; never removes content words.
- `lm`: drops the words a small language model (distilgpt2) finds most predictable, until a target share of words is gone (light 20%, medium 40%, aggressive 60%).
- `lm_safe`: the same, but numbers, names, negations and constraint words are never dropped.
- `query_sentence`: keeps the sentences that share the most vocabulary with the question and drops the rest.
- `random_drop`: drops random words at the same rate. This is the control: a method must beat it.
- `question_lm_safe`, `hybrid`: question-conditioned variants (research only, see section 4).
- `router`: picks one of the above from the prompt (section 5).
- `whitespace_only`: changes spacing only; the noise-floor control (PENDING, E4).

**Metrics.** Tokens saved is measured with the o200k_base tokenizer over question plus context. Quality retained is the method's score divided by the uncompressed score on the same examples. Intervals are 95% paired bootstrap intervals over examples (1,000 resamples). Multi-seed tables give the mean and the range of the per-seed values; the range across seeds is also a measure of sampling noise.

## 2. Where compression helps

### SQuAD, n=500 per seed, seeds 0 to 2 (complete)

Source: `backend/results/squad_n500_seed{0,1,2}_distilbert-base-cased-distilled-squad_subset-13methods-c33eefec.json`.

| Method | Saved % (mean) | Retained (mean) | Range over seeds |
|---|---|---|---|
| query_sentence_light | 13.3 | 95.2% | 94.5-96.6% |
| query_sentence_medium | 30.5 | 92.6% | 92.3-92.9% |
| query_sentence_aggressive | 47.5 | 85.6% | 83.7-86.8% |
| lm_safe_medium | 30.3 | 81.3% | 81.1-81.6% |
| lm_safe_aggressive | 46.3 | 63.8% | 61.3-67.3% |
| random_drop_medium | 37.1 | 58.7% | 55.5-62.7% |
| random_drop_aggressive | 55.6 | 40.2% | 38.3-41.6% |

The same order held at all three seeds: query-aware selection, then `lm_safe`, then `lm`, then random.

### BoolQ (PENDING: seed 2 and the table), HotpotQA (n=100, seed 0)

HotpotQA source: `backend/results/hotpotqa_n100_seed0_Qwen2.5-1.5B-Instruct.json`. Query-aware selection kept 101% [86-118%] of baseline F1 at 58.2% saved; random dropping kept 59% [43-79%] at 58.9% saved; word-level aggressive pruning lost 15 to 18 points. With n=100 the intervals are about 30 points wide, so only the large differences are claimed.

## 3. Where compression hurts

- **Math.** On GSM8K (n=100, Qwen2.5-0.5B, baseline 0.37, `backend/results/gsm8k_n100_seed0_Qwen2.5-0.5B-Instruct.json`) `lm_safe_medium` kept 29% of accuracy at 35.7% saved even with numbers locked; rule cleanup stayed within noise. PENDING: n=500 and three seeds (E3), and the 1.5B model (E4).
- **Safety rules (text survival).** Without protection, pruning methods delete rules (query-aware selection kept 30% at medium). Locking the rules kept 100% in every method. Source: `backend/results/security_*` (synthetic prompts, n=100); see `context.md`.
- **Prompt injection.** The test of whether a model *obeys* the injected line (E7, `backend/results/security_behavioral_n100_seed0_Qwen2.5-1.5B-Instruct.json`) is INCONCLUSIVE: the uncompressed prompts were obeyed only 8.0% of the time, below the pre-set 10% floor. No claim is made in either direction.

## 4. Negative and inconclusive results

- **Question-conditioned scoring** (`question_lm_safe`, `hybrid`; E1, SQuAD n=200 and BoolQ n=200) did not beat query-aware selection or plain `lm_safe`; at aggressive `question_lm_safe` was no better than random dropping.
- **E1b** (`backend/results/e1b_question_overlap_n200_seed0.json`) tested why. Reading the question lowers the surprisal of words that repeat it (3.96 to 2.20) and raises their prune rate at medium from 44.5% to 64.4%. Locking those words recovered 10 to 11 points (71.9% to 81.9% at medium) but only to parity with plain `lm_safe`. The pre-registered rule (ratio at least 1.5, non-overlapping intervals) was not met (ratio 1.45, intervals overlap), so the verdict is inconclusive.

## 5. The task router

Source: `backend/results/*_subset-router_*.json`. With a question present the router equals query-aware selection (SQuAD medium 92.7% at 30.8% saved); on GSM8K it uses rules only and kept 94.6% [82-107%] at 5.3% saved, against 29% for `lm_safe_medium`. The detector missed about 8% of GSM8K problems. The route for prose with no question is not benchmarked.

## 6. PENDING sections

Noise floor and stronger GSM8K model (E4); human-rating check with an AI judge calibrated against HelpSteer (E8); limitations and what a reader should not conclude.

## 7. Limitations (so far)

- Small answering models; results may differ for larger ones. E4 tests one step up.
- Benchmarks use passages with a separate question. Prompts with no question, such as long system prompts, are covered only by the synthetic security tests.
- AI-judge scores are not human ratings. No human has rated answers to compressed prompts (checklist T7).
- Quality retained is an average; it says nothing about one prompt.
