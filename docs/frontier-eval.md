# Frontier-model evidence: pre-registration

Written 2026-12-13, before any frontier run. Not run yet: it needs the owner's API keys and costs money.

## Question

Our instruction-following evidence used a small local answer model (Qwen2.5-1.5B-Instruct). Do the
compressions users actually get keep frontier models following instructions just as well?

## Design

- Data: IFEval, the held-out half (n=271) of the fixed split in `backend/app/prose_eval.py` (seed 0).
  That half has been used before with the local model; using it with new answer models does not tune
  anything, because nothing in the compressor changes between runs.
- Answer models: one OpenAI and one Anthropic model the owner chooses (suggested: `gpt-5-mini` and
  `claude-sonnet-5-5`), each called once per distinct prompt with the provider's default settings,
  1,024 output tokens at most.
- Variants: `original`, `rules`, `auto_light`, `auto_medium` (what Auto returns at each level on the
  hosted service).
- Scoring: Google's IFEval checker (strict), as in `prose_eval.py`. Metric: instructions followed
  relative to the original prompts (`retained`), with a paired-bootstrap 95% interval (2,000 rounds, seed 0).

## Pass marks (fixed now)

- A variant is SAFE on a model when `retained >= 0.95` and the 95% lower bound `>= 0.90`.
- The public claim "Auto is safe on frontier models" needs `auto_medium` SAFE on every model run. If
  it fails on any, the result is published as a failure, and the claim is limited to what passed.

## Cost and how to run

The dry run counts 322 distinct calls and 15,438 input tokens (only prompts that compression changes
need new answers). Estimated: about $0.29 on gpt-5-mini and $1.48 on claude-sonnet-5-5, using
approximate list prices.

```bash
cd backend
python -m app.frontier_eval --model gpt-5-mini --dry-run
OPENAI_API_KEY=... python -m app.frontier_eval --model gpt-5-mini --max-dollars 5 --yes
ANTHROPIC_API_KEY=... python -m app.frontier_eval --model claude-sonnet-5-5 --max-dollars 5 --yes
```

Needs `datasets` and the IFEval checker data already in `backend/data/ifeval`. Answers are cached, so
a re-run or re-score costs nothing. Results: `backend/results/frontier_ifeval_<model>_n271.json`. Add
them to `docs/evidence.md` whatever they show.
