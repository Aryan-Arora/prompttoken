# Toksnip

**Shorten the text you send to AI models without losing what matters.** Live at
**[toksnip.vercel.app](https://toksnip.vercel.app)**.

AI models charge per token, and a lot of what people send is waste: repeated log lines, whole
documents when one part answers the question, filler. Toksnip cuts it, shows exactly what it removed,
keeps anything you protect byte-for-byte, and flags any number, name or negation it dropped.

## What it does

`auto` picks a method for each input:

| Input | Method | Measured result |
|---|---|---|
| Logs and stack traces | Collapse repeated lines; keep every distinct warning/error and unusual values | Up to 90% shorter; no distinct error lost; a planted slow request kept 100% of the time |
| Document + question (RAG) | Keep the sentences that answer it; the question can be typed inside the text | SQuAD, n=2,000: 46% fewer words with the answer still present 93% of the time (aggressive) |
| Ordinary prompts | Light LLMLingua-2 pruning with rule sentences locked (local install) | 16% shorter; instruction following unchanged on IFEval (n=271) |
| Maths problems | Left unchanged | Word pruning broke GSM8K answers, so it is not used |

Every change is tested against a pass mark written down before the run; failures are recorded and
not shipped. Full numbers, methods and negative results: [docs/evidence.md](docs/evidence.md).

## Ways to use it

- **Website:** paste text or upload PDF, Word, text and log files (read in the browser).
- **API:** `POST /v1/compress` with an API key, a free monthly allowance, and a savings dashboard
  (tokens and money saved). [Docs](https://toksnip.vercel.app/docs#api)
- **Drop-in proxy:** run `toksnip-proxy` and point `OPENAI_BASE_URL` / `ANTHROPIC_BASE_URL` at it;
  every call is compressed with no code changes, on your machine. [sdk/python](sdk/python)
- **Python SDK:** wrap an OpenAI or Anthropic client (sync or async) so long prompts are shortened
  before they are sent. Cache-aware: the cached part of a request is left alone, and the savings
  from compression and from the provider's cache are reported together. [sdk/python](sdk/python)
- **MCP server for Claude, Cursor and VS Code:** reads files and command output itself, so only the
  short version enters the chat: 34% fewer conversation tokens across real logs, test output and a
  document. Works offline; installs on macOS, Linux and Windows (`uvx`, `pip`, Docker). [docs/mcp.md](docs/mcp.md)
- **Log integrations:** `toksnip-logs` pulls from Grafana Loki, Datadog or an OpenTelemetry pipeline
  and prints the compacted logs; the MCP server can fetch them itself. [docs/log-integrations.md](docs/log-integrations.md)
- **Mac app:** select text anywhere and press **⌘⇧K** to replace it with a shorter version.

## Architecture

React + Vite frontend, Python FastAPI backend, Postgres (Neon) for accounts, API keys and usage
counts (never prompt text), deployed on Vercel. Every interface (website, API, MCP, SDK, Mac app)
calls the same service layer, so compression rules and protected-text guarantees cannot drift.
CI runs backend and SDK tests with Postgres, builds the frontend, audits dependencies, scans for
secrets, builds the Docker image and installs the MCP server on Linux, Windows and macOS.

Project notes for contributors and coding agents: [context.md](context.md) (architecture and API
contract), [AGENTS.md](AGENTS.md) (change log), [checklist.md](checklist.md).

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
