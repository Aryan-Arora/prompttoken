# PromptToken Analyzer & Compressor

Status: tokenizer analyzer, rule-based and model-based compression with protected spans, diff and savings report, prompt linter, meaning-risk check, SQuAD benchmark on two QA models, security experiment, and a Benchmark tab are built. GSM8K benchmark done. Details and results: [context.md](context.md).

## Run the backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

First request downloads the TinyLlama tokenizer files (~a few MB, cached after that).

## Run the frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Paste a prompt, pick tokenizers, hit Analyze.

## What's here

- `backend/app/tokenizers.py` — local tokenizer registry: OpenAI, TinyLlama, Qwen 3, Mistral v3, BERT and GPT-2
- `backend/app/main.py` — `POST /tokenize` endpoint
- `frontend/src/App.jsx` — prompt box, tokenizer picker, token highlighter

- `backend/app/compressor.py` — rule-based compressor (filler removal, near-duplicate sentence removal, whitespace), protected spans, diff segments
- `frontend/src/Compress.jsx` — compress screen: lock spans, diff, savings report
- `backend/app/risk.py`, `backend/app/lint.py` — meaning-risk check and prompt linter (`POST /lint`)
- `backend/app/lm_pruner.py`, `backend/app/methods.py` — DistilGPT-2 pruning, Qwen question-conditioned pruning, query-aware selection, hybrid, and all benchmark methods
- `backend/app/benchmark.py` — `pip install -r requirements-ml.txt && python -m app.benchmark --task squad --n 200 --seed 0` (also `--task gsm8k`, `--model`, `--tokenizer`); results in `backend/results/`
- `backend/app/security.py` — `python -m app.security --n 100 --seed 0`
- `frontend/src/Benchmark.jsx` — Benchmark tab: chart, results table, failure examples, security tables, run button
- Tests: `cd backend && pip install pytest && python -m pytest`

## Next

Try a hybrid method and a stronger scorer, test larger solver models, write up the results.
