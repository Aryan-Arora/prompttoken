# Handoff prompt

Paste everything in the block below into GPT/Codex.

```text
You are taking over PromptToken Analyzer & Compressor from another AI assistant (Claude). I own the project; you are now my engineering partner on it.

REPO
https://github.com/Aryan-Arora/prompttoken (branch main). Read context.md first, then README.md. If context.md has no "BoolQ results" section, you are looking at an old copy: tell me before changing anything.

WHAT IT IS
A developer tool that shows how a prompt tokenizes, compresses it, and reports what was saved. The v1 goal is evidence: how many tokens can be removed before answer quality measurably drops, including where compression hurts.

STACK
FastAPI backend (Python 3.13, backend/), React + Vite frontend with plain CSS (frontend/).
Run backend:  cd backend && pip install -r requirements.txt -r requirements-ml.txt && uvicorn app.main:app --port 8000
Run frontend: cd frontend && npm install && npm run dev   (port 5173)
Tests:        cd backend && pip install pytest && python -m pytest   (34 passed on 2026-11-29)

WHERE IT STANDS
Built: tokenizer analyzer, prompt linter, rule-based and model-based compression with protected spans, query-aware sentence selection, meaning-risk check, Benchmark tab, security experiment, benchmarks on SQuAD, GSM8K, BoolQ and HotpotQA.
Findings (seed 0, small models, do not generalize):
- SQuAD, about 30% saved: query-aware selection keeps 91-93% of F1, LM pruning 79-85%, random dropping about 56%.
- GSM8K, about 36% saved: LM pruning keeps 29% of accuracy; protecting numbers and names does not help.
- BoolQ, about 30% saved: query-aware and risky-word-safe pruning show no measurable loss; aggressive word pruning does.
- Security: unprotected pruning deletes safety rules; locking them as protected spans kept 100%.
- HotpotQA: NOT usable. Baseline F1 is only 0.16, so retained values (up to 178%) mean nothing yet.

YOUR TASKS, IN ORDER
1. Add a hybrid method: query-aware sentence selection, then safe word pruning inside the kept sentences.
2. Add a question-conditioned scorer using a stronger small LM than distilgpt2.
3. Rerun HotpotQA with an answerer that has a usable baseline. Also fix the chart, which clips values above 110%.
4. Compare against the existing results on the same n and seed, then on larger n and more seeds.
Separately, we have an open architecture discussion. Before any refactor, ask me whether the target is a research artifact, a developer tool or a product.

RULES
- Protected spans are copied byte for byte: protected.intact must equal protected.total.
- The deduper must never merge sentences that differ in negations, numbers or names.
- Never present quality retained as measured for a single prompt; it is measured only in benchmark runs.
- Dollar figures use a placeholder rate. Do not quote them as real.
- Report negative and inconclusive results honestly, with confidence intervals and the baseline score.
- Do not break the API contract in context.md without updating both sides.
- The repo is public: never commit secrets, API keys or personal data.
- Work on a branch and ask me before pushing to main.

START BY
Reading context.md, running the tests, and telling me your plan for task 1 before writing code. Update context.md whenever you finish a piece of work.
```
