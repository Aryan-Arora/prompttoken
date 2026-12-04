# Toksnip

A developer tool to inspect how prompts tokenize, compress them with protected text, and measure how compression affects answer quality. Toksnip uses one shared service for the product UI, local API, and local MCP server. See [context.md](context.md) for API details and benchmark results.

The public HTTP contract is frozen at API v1. OpenAPI reports version `1.0.0`, and responses include `X-Toksnip-API-Version: 1`.

## Product direction

Toksnip is prompt-compression infrastructure for developers. It is not a RAG-specific product; retrieval context is one use case alongside system prompts, tool instructions, agent context, API payloads, and CI regression checks.

- **Available:** React workspace, Apple Silicon app, FastAPI endpoints, protected-span compression, and benchmark evidence.
- **MCP:** local, consent-first Analyze and Compress previews are available now; benchmark tools and signed cross-platform packages remain future work.
- **Principle:** every interface must use the same compression rules, protected-span guarantees, and benchmark semantics.

The implementation sequence and proposed MCP tool boundary are documented in [docs/product-direction.md](docs/product-direction.md).

The first local MCP server is available in `backend/app/mcp_server.py`. It exposes read-only analysis and compression previews and has no tool that can paste, forward, or submit a prompt. See [docs/mcp.md](docs/mcp.md) for setup and the consent boundary.

On Apple Silicon, `./mcp-runtime/build-macos.sh` produces a standalone MCP archive with bundled CPython, tokenizer data, an atomic installer, and a SHA-256 checksum. Users do not need a repository checkout or system Python after receiving the archive.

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

Open [Toksnip](http://localhost:5173). The landing page links to three workspaces.

- `/analyze` compares token counts across eight tokenizers and shows prompt lint findings.
- `/compress` trims prompts, protects selected text, and shows the diff and token savings.
- `/benchmarks` shows saved experiments and runs new comparisons by dataset, answer model, tokenizer, and seed.
- `/account` optionally stores only results the user explicitly saves. Users can delete individual items or permanently delete every saved prompt and their Neon Auth identity.

Use `npm run build` to generate the static frontend. For a hosted setup, build with `VITE_API_URL=/api`, proxy `/api/*` to FastAPI with the prefix stripped, and serve `index.html` for application routes.

The footer links to documentation, support, privacy, and terms. Configure the public operator name and privacy contact using `frontend/.env.example` and an ignored `frontend/.env.local` for local builds. Vite includes these values in the built website and desktop app. Confirm the deployment's privacy practices before publishing.

Account APIs require a Neon bearer JWT. Browser-originated account mutations must come from the exact trusted production or local Vite origins; command-line, MCP, and native bearer clients may omit the `Origin` header. See [the account security review](docs/account-security.md).

## Build the macOS app

On an Apple Silicon Mac with macOS 14 or later, use Xcode command-line tools, Node.js, and uv to build the app.

```bash
npm ci --prefix frontend
./desktop/build-macos.sh
open desktop/dist/Toksnip.app
```

The app bundles Python and starts its own local backend. It opens with the 3D Analyze and Compress cards and includes Benchmarks. The default token counters are bundled for offline use. Optional tokenizers, language models, and datasets can download files on first use. Saved desktop runs are stored in `~/Library/Application Support/Toksnip/results`.

## What's here

- `backend/app/tokenizers.py` — local tokenizer registry: OpenAI, TinyLlama, Qwen 3, Mistral v3, BERT and GPT-2
- `backend/app/main.py` — FastAPI application assembly and middleware
- `backend/app/routes.py`, `backend/app/api_models.py` — public routes and request schemas
- `backend/app/benchmark_jobs.py`, `backend/app/result_store.py` — local benchmark jobs and recorded-result access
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
