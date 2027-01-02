# Toksnip

**Toksnip compresses prompts, server logs and documents before they reach a language model.** [Try the web editor](https://toksnip.com/compress) or [set up local MCP](docs/mcp.md).

Inspect token counts, protect exact spans and review the diff before using a shorter prompt. Risk flags can miss changes. Keep a copy of the original, especially when debugging.

## What the measurements show

| Input | Observation | Important limit |
|---|---|---|
| Server logs | Medium saved 1.2% to 94.2% of input tokens on eight fixed 2,000-line LogHub samples. No distinct warning or error message was lost. | These are sample counts. They do not measure debugging success. |
| Written instructions | Light LLMLingua-2 pruning saved 16.4% of tokens on 271 held-out IFEval prompts (seed 0). Qwen2.5-1.5B-Instruct followed 49.1% of instructions originally and retained 101.4% of that score (95% CI 93.1–111.7%). | The interval allows a loss. Medium safe LM pruning saved 34.6% but retained only 82.3% (95% CI 73.4–92.3%). |
| Document and question | The aggressive setting removed 46.2% of words across 2,000 SQuAD examples and kept the answer text in 92.8%. | Answer presence alone does not measure answer quality. |
| Maths | Word pruning hurt performance in GSM8K tests. | Auto can leave quantitative prompts unchanged. |

Guides: [fix “Prompt is too long”](https://toksnip.com/prompt-is-too-long) · [Claude Code /compact](https://toksnip.com/claude-code-compact) · [how Claude Code and Codex use tokens](https://toksnip.com/claude-code-codex-tokens) · [what prompt compression is](https://toksnip.com/prompt-compression) · [RTK vs Headroom vs Toksnip](https://toksnip.com/rtk-vs-headroom) · [LLMLingua vs Toksnip](https://toksnip.com/llmlingua-vs-toksnip) · [grep vs log compression](https://toksnip.com/grep-vs-log-compression) · [prompt caching vs compression](https://toksnip.com/prompt-caching-vs-compression) · [what Toksnip helps with](https://toksnip.com/how-toksnip-helps)

**Check it yourself:** `uv run https://toksnip.com/check-savings.py` repeats the log test on your computer (34.3% fewer tokens over all eight logs). Add a file name to measure your own text. The logs were also used while building Toksnip, so your own files are the better test.

[Methods, baselines and negative results](docs/evidence.md) · [Downloadable aggregate measurements](frontend/src/measurements.json)

## Use Toksnip with Claude Code

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run:

```sh
uvx toksnip@latest setup
```

It connects Toksnip to Claude Code, Codex and Cursor and shows the saving on a sample log. To add it to Claude Code by hand instead: `claude mcp add toksnip -- uvx --from toksnip toksnip-mcp`.

Ask the host to use `read_file_compressed` on a non-sensitive log before pasting the text. The [PyPI server](https://pypi.org/project/toksnip/) processes it locally and returns a preview. The host can pass that result to its model. The MCP server cannot paste into chat or submit messages.

## Ways to use it

- **Website:** paste text or upload PDF, Word, text and log files (read in the browser).
- **API:** `POST /v1/compress` with an API key, a free monthly allowance, and a savings dashboard
  (tokens and money saved). [Docs](https://toksnip.com/docs#api)
- **Drop-in proxy:** run `toksnip-proxy` and point `OPENAI_BASE_URL` / `ANTHROPIC_BASE_URL` at it;
  every call is compressed with no code changes, on your machine. [sdk/python](sdk/python)
- **Python SDK:** wrap an OpenAI or Anthropic client (sync or async) so long prompts are shortened
  before they are sent. Cache-aware: the cached part of a request is left alone, and the savings
  from compression and from the provider's cache are reported together. [sdk/python](sdk/python)
- **MCP server for Claude, Cursor and VS Code** — In [ten fixed examples](backend/results/mcp_file_tool_savings.json), file text totaled 960,013 tokens. Tool arguments and replies totaled 637,923 (33.6% fewer), excluding roughly 300 tokens of tool description. This comparison uses o200k_base and measures token counts only. [Setup instructions](docs/mcp.md)
- **Log integrations:** `toksnip-logs` pulls from Grafana Loki, Datadog or an OpenTelemetry pipeline
  and prints the compacted logs; the MCP server can fetch them itself. [Setup page](https://toksnip.com/connect-logs), [full guide](docs/log-integrations.md)
- **Mac app (Apple Silicon, macOS 14 or later):** type or select text in any app and press a shortcut you choose. A preview shows the long and the short version side by side, and you choose which one to use. [docs/mac-app.md](docs/mac-app.md)

## Architecture

React + Vite frontend, Python FastAPI backend, Postgres (Neon) for accounts, API keys and usage
counts (never prompt text), deployed on Vercel. Every interface (website, API, MCP, SDK, Mac app)
calls the same service layer, so compression rules and protected-text guarantees cannot drift.
CI runs backend and SDK tests with Postgres, builds the frontend, uses the site in a browser from sign-up
to payment and deletion ([docs/ci.md](docs/ci.md#browser-tests)), audits dependencies, scans for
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

- `/analyze` compares token counts across available tokenizers and shows prompt lint findings.
- `/compress` trims prompts, protects selected text, and shows the diff and token savings.
- `/benchmarks` shows saved experiments and runs new comparisons by dataset, answer model, tokenizer, and seed.
- `/account` optionally stores only results the user explicitly saves. Users can delete individual items or permanently delete every saved prompt and their Neon Auth identity.

Use `npm run build` to generate the static frontend. For a hosted setup, build with `VITE_API_URL=/api`, proxy `/api/*` to FastAPI with the prefix stripped, and serve `index.html` for application routes.

The footer links to documentation, support, privacy, terms, the cancellation and refund policy, shipping and delivery, and contact (see `docs/legal/README.md`). Configure the public operator name, contact email and address using `frontend/.env.example` and an ignored `frontend/.env.local` for local builds. Vite includes these values in the built website and desktop app. Confirm the deployment's privacy practices before publishing.

Account APIs require a Neon bearer JWT. Browser-originated account mutations must come from the exact trusted production or local Vite origins; command-line, MCP, and native bearer clients may omit the `Origin` header. See [the account security review](docs/account-security.md).

## Build the macOS app

On an Apple Silicon Mac with macOS 14 or later, use Xcode command-line tools, Node.js, and uv to build the app.

```bash
npm ci --prefix frontend
./desktop/build-macos.sh
open desktop/dist/Toksnip.app
```

The app bundles Python and starts its own local backend. It opens on your stats (counts kept on this Mac only) and includes Compress, Analyze and Benchmarks. The default token counters are bundled for offline use. Optional tokenizers can download files on first use. The app leaves out PyTorch, so the methods that need a language model and new benchmark runs need the full local setup. `bash desktop/make-dmg.sh` turns the app into a disk image. Saved desktop runs are stored in `~/Library/Application Support/Toksnip/results`.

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
