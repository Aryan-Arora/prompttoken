# PromptToken Analyzer & Compressor

A local developer tool to inspect how prompts tokenize, compress them with protected text, and measure how compression affects answer quality. See [context.md](context.md) for API details and benchmark results.

## Run the backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-ml.txt
uvicorn app.main:app --reload --port 8000
```

The first use of a tokenizer or model downloads its files. You can install only `requirements.txt` for tokenization, linting, and compression methods that don't use a language model.

## Run the frontend

```bash
cd frontend
npm install
npm run dev
```

Open [PromptToken](http://localhost:5173). The landing page links to three workspaces.

- `/analyze` compares token counts across eight tokenizers and shows prompt lint findings.
- `/compress` trims prompts, protects selected text, and shows the diff and token savings.
- `/benchmarks` shows saved experiments and runs new comparisons by dataset, answer model, tokenizer, and seed.

Use `npm run build` to generate the static frontend. For a hosted setup, build with `VITE_API_URL=/api`, proxy `/api/*` to FastAPI with the prefix stripped, and serve `index.html` for workspace routes.

## What's here

- `backend/app/tokenizers.py` — local tokenizer registry: OpenAI, TinyLlama, Qwen 3, Mistral v3, BERT and GPT-2
- `backend/app/main.py` — `POST /tokenize` endpoint
- `frontend/src/App.jsx`, `frontend/src/Home.jsx` — navigation and landing page
- `frontend/src/Analyze.jsx` — editor, tokenizer picker, token highlighter, and lint

- `backend/app/compressor.py` — rule-based compressor (filler removal, near-duplicate sentence removal, whitespace), protected spans, diff segments
- `frontend/src/Compress.jsx` — compress screen: lock spans, diff, savings report
- `backend/app/risk.py`, `backend/app/lint.py` — meaning-risk check and prompt linter (`POST /lint`)
- `backend/app/lm_pruner.py`, `backend/app/methods.py` — DistilGPT-2 pruning, Qwen question-conditioned pruning, query-aware selection, hybrid, and all benchmark methods
- `backend/app/benchmark.py` — `pip install -r requirements-ml.txt && python -m app.benchmark --task squad --n 200 --seed 0` (also `--task gsm8k`, `--model`, `--tokenizer`); results in `backend/results/`
- `backend/app/security.py` — `python -m app.security --n 100 --seed 0`
- `frontend/src/Benchmark.jsx` — chart, results table, failure examples, security comparisons, and run controls
- Tests: `cd backend && pip install pytest && python -m pytest`

## Next

Compare the new compression methods across seeds and sample sizes, then document the results.
