# Toksnip — context for collaborators (GPT/Codex/Claude)

Read this first. It says what exists, what is fixed, what is open, and what not to break.

## What this is

A prompt-compression developer tool: paste a prompt, see how it tokenizes across tokenizer families, compress it, and see exactly what was saved. The product uses one shared service for the UI, local API, and local MCP adapter. RAG is one use case, not the product category. The goal of v1 is evidence, not a demo: show how many tokens can be removed before answer quality measurably drops, including cases where compression hurts. Full PRD plan: 4 weeks (Analyzer, Baseline compressor, Model-based pruning, Evaluation).

Non-goals for the research v1: billing, training a compression model, real-time API proxying, image/audio tokens. Optional hosted accounts and explicit result saving were added later as a product layer; anonymous Analyze and Compress remain available.

## Website opening animation (2027-01-02)

The web build inlines `frontend/src/intro.html` outside the React root. Droplets form the outlined Toksnip name while the first route loads. The Foldcut mark wipes it away when React commits that route inside Suspense, including a lazy workspace. The word gets at least 420 ms from startup, followed by an 865 ms wipe and reveal. The homepage stack starts assembling as the curtain drains. The overlay does not wait for API calls, billing or analytics.

A tap, key or wheel skips it. A six-second fallback releases the page if the bundle stalls. Hash links, reduced motion, disabled scripting, the Mac build and navigation within the SPA bypass the intro. Test with `python3 scripts/check-workspaces.py` from `frontend/` against the local production build on port 5173.

## Website input checks (2026-12-26, updated 2027-01-02)

The prerendered Analyze and Compress prompts are read-only and their submit buttons are disabled until React can preserve edits. Compress loads a linked example before unlocking. This prevents a paste during page startup from reverting to the default sample. The local Chrome check covers the static forms and then exercises both interactive editors.

Transcripts may contain literal chat markers. Analysis, lint and compression count them as ordinary text. GPT counters and fast byte tokenizers now display text from character offsets. When several tokens share a character, earlier pieces can have empty text. Preserve their IDs and the full token count. BERT retains its WordPiece labels.

The duplicate check in compression and lint compares ordered positions of capitalized words, numbers and negations, including the first word. This is a conservative heuristic. It can retain more text. It does not identify every name or infer meaning. The test suite ignores local dotenv files, isolates request budgets per test and uses `TEST_DATABASE_URL` for disposable Postgres integration tests.

The web editor keeps protected ranges with the shared draft while switching between Analyze and Compress. Changing the text clears the ranges. Clear discards the analysis too. The token map groups empty byte pieces with their character and lists the associated IDs. The fallback tokenizer list uses the server IDs. Compression waits for a file read to finish. Selecting an example updates the example link, and editing or uploading removes the example parameter. Only the sample ID goes in the URL.

Run `python3 frontend/scripts/check-workspaces.py` with Chrome, Python Playwright and a local frontend on port 5173. The checks exercise a transcript, Unicode, switching tools with a lock and a slow upload. They use synthetic text and block nonlocal API requests.

## Status

| Week | Scope | State |
| --- | --- | --- |
| 1 | Tokenizer analyzer (`/tokenize`, Analyze tab) | Done |
| 2 | Rule-based compressor, protected spans, diff, savings report (`/compress`, Compress tab) | Done, 10 backend tests pass |
| 2.5 | Early benchmark (SQuAD, rule-based + controls), meaning-risk check, prompt linter | Done |
| 3 | DistilGPT-2 pruning, query-aware selection, Qwen2.5-0.5B question-conditioned pruning, hybrid query+safe pruning | Done; benchmarked on SQuAD and BoolQ (2026-12-04): they do not beat query-aware selection or lm_safe |
| 4 | Benchmark runner (SQuAD on 2 models, GSM8K, HotpotQA, BoolQ), Benchmark tab, security experiment | Done; HotpotQA rerun complete (below); write-up outstanding |
| MCP | Shared Analyze/Compress services plus local stdio MCP server | Initial server and Apple Silicon standalone builder done; benchmark tools and other platforms remain |
| Accounts | Neon Managed Better Auth plus explicitly saved prompt results | Live origin configured on 2026-12-03; full signup/save/delete production flow remains |
| API and SaaS (2026-12-11) | API keys, `/v1/compress` with a free monthly allowance, usage counts, savings dashboard, Python SDK, pip/uvx/Docker MCP | Built on `feature/startup-product`; production needs migration `002_api_keys_usage.sql`; billing not built (see `docs/business.md`) |

Git: work through the HotpotQA/BoolQ runs was pushed to `origin/main` on 2026-11-29. Check `git status` and the remote before relying on this line.

## Layout

```
backend/
  app/main.py          FastAPI application assembly and middleware
  app/routes.py        public HTTP route definitions
  app/api_models.py    public request schemas
  app/benchmark_jobs.py local benchmark job validation and orchestration
  app/result_store.py  benchmark result-file persistence
  app/services.py      shared prompt services used by FastAPI and MCP
  app/mcp_server.py    local stdio MCP server: tokenizer list, analysis, compression preview
  app/tokenizers.py    local registry: OpenAI, TinyLlama, Qwen 3, Mistral v3, BERT, GPT-2
  app/compressor.py    rule-based compressor + diff segments + protected-span handling
  app/risk.py          meaning-risk check: risky tokens removed and absent from the output
  app/lint.py          prompt linter: whitespace, long numbers/strings, emoji, non-Latin, filler, repeats
  app/lm_pruner.py     model-based pruning (lm), keep_risky, query-aware sentence selection
  app/methods.py       every method under test behind one signature; all honour protected spans
  app/benchmark.py     savings-vs-quality harness (squad, gsm8k, hotpotqa, boolq), CLI, results in backend/results/
  app/security.py      guardrail-survival and injection-persistence experiments
  tests/test_compressor.py
frontend/              Vite + React, plain CSS
  src/App.jsx          routing, shared prompt text, tokenizer catalog
  src/Home.jsx         landing page and real compression example
  src/InfoPages.jsx    documentation, support, privacy notice, and preview terms
  src/SiteFooter.jsx   product, resource, and legal navigation
  src/Analyze.jsx      tokenizer comparison, token view, and lint
  src/Compress.jsx     compression, protected text, diff, and savings
  src/WorkspaceGuide.jsx  scroll-driven 3D walkthroughs for Analyze and Compress
  src/Benchmark.jsx    historical results, benchmark runner, and evidence
desktop/               standalone Apple Silicon app, bundled runtime build, and local server
```

Run: backend `uvicorn app.main:app --port 8000` (venv in `backend/.venv`), frontend `npm run dev` (port 5173). CORS allows exactly the production origins `https://toksnip.com` and `https://www.toksnip.com` (added 2026-12-22 and 2026-12-23, before the domain was connected) and `https://toksnip.vercel.app`, and the local Vite origins `http://localhost:5173` and `http://127.0.0.1:5173`.

## Product frontend

Home, Analyze, Compress, and Benchmarks share a charcoal, smoky white, and gray design system. The palette, semantic colors, and default controls live in `frontend/src/App.css`. The benchmark chart uses marker shapes and line patterns to distinguish methods in grayscale. The landing preview shows a real rule-based compression from 12 to 9 `o200k_base` tokens.

Toksnip uses the Fold Cut mark. Its two stepped forms are separated by a diagonal gap. The header, footer, and favicon share `frontend/public/mark.svg`.

The landing hero uses a code-built interactive compression example in place of the original generated sculpture. It compares the exact original and compressed token pieces and shows the protected phrase. The landing page keeps benchmark evidence tied to its recorded data, model, seed, and confidence intervals.

The live product uses system UI and monospace fonts, with no bundled font files or remote font requests. Landing motion animates the demo on entry, the example when its view changes, and the workflow and evidence sections when they enter the viewport. Analyze and Compress keep the scroll-driven 3D walkthroughs, and the guide suspends updates offscreen or in a hidden tab. Reduced-motion mode keeps the examples and walkthrough text available without motion.

The responsive landing page at `/` links to `/analyze`, `/compress`, and `/benchmarks`. Analyze and Compress share prompt text, and all three workspaces use the backend tokenizer catalog. Compress converts browser selection offsets into Unicode code-point offsets before sending protected spans. Word pruning preserves whitespace-only locks. Benchmark runs accept a seed, keep their progress visible across page navigation, and save a new result file for each run started from the UI. The chart includes the full confidence intervals and flags the historical HotpotQA baseline as inconclusive. Browser checks at desktop and 390px covered live tokenization and lint, rules and hybrid compression, loading saved results, and completing a five-example SQuAD run.

Analyze groups the editor and tokenizer choices in one form and puts the token count comparison beside the token viewer. Compress guides the user through prompt editing, protection, settings, and review, with explicit before and after counts and the copyable prompt beside the diff. Both pages link to an optional 3D walkthrough below the workspace. Its layers change at each scroll step using API-verified examples. Reduced-motion mode shows a static illustration and the full written steps.

The web product uses a shared graphite navigation bar, clearer landing actions, and matching Analyze and Compress forms with keyboard submission. Benchmarks groups saved runs by dataset, lets users toggle chart series and sort the results table, and links directly from affected-example counts to the examples. The archived HotpotQA warning, baselines, and confidence intervals are shown in the evidence UI.

Optional accounts use Neon Managed Better Auth. Analysis and compression still work anonymously. Prompt text is never added to an account automatically: the user must choose **Save to account** on a completed result. FastAPI verifies Neon's short-lived EdDSA JWT against the managed JWKS (signature, expiry, and issuer and audience, which are both the auth URL's origin) and scopes every saved-run query to the token's `sub` claim. Saved results live in the Neon `prompt_runs` table and can be reopened or deleted from `/account`. `DELETE /account` removes all of that user's stored data and then the sign-in itself, a delete on `neon_auth."user"` in the same database (`app/identity.py`; sessions and the password hash cascade). Managed Better Auth keeps `/delete-user` disabled and has no setting for it. The sign-in goes last, and only if every earlier step worked, so a failed deletion can be retried. Local development reads the Vercel integration environment from the ignored root `.env.local`; no credentials belong in the repository.

The Vercel deployment includes recorded benchmark JSON for evidence browsing but returns 503 when asked to start a new benchmark. Benchmark jobs remain local-only because they are model-heavy, write result files, and the in-memory job registry is not durable across serverless invocations.

The macOS app uses AppKit and WebKit with the same Vite frontend. It opens on Stats, with a side menu for Compress, Analyze, Activity, Benchmarks and Settings; the counts stay in a file on the Mac (`backend/app/local_stats.py`, `desktop/stats_api.py`, see `docs/mac-app.md`). Browser sign-in is optional: it makes an API key for the Mac, which reads account totals from `GET /v1/usage` and ends itself with `DELETE /v1/key`. The bundle contains CPython, the FastAPI backend, and the default token tables. The backend starts on a private loopback port, authenticates the WebKit session, and exits with the app. Desktop builds use `VITE_TOKSNIP_DESKTOP=1` and same-origin API requests. Saved runs are written to `~/Library/Application Support/Toksnip/results`. The build script produces a locally signed Apple Silicon bundle of about 207 MB. It leaves out PyTorch and `datasets`, so `lm`, `question_lm`, `hybrid` and new benchmark runs are marked as not in this app. The user chooses the global shortcut on first launch (⌘⇧K is suggested) and can change it from the menu bar icon. Pressing it opens a preview with the shorter text, the token counts and the percentage saved, and nothing changes until the user picks Replace (needs the Accessibility permission) or Copy. The app is ad-hoc signed, not notarized. `.github/workflows/mac-app.yml` attaches the disk image to each published release; see `docs/mac-app.md`.

The footer links to `/docs`, `/support`, `/privacy`, and `/terms` on web and Mac. These pages render without loading API data. The legal pages describe the local and self-hosted preview. The operator name and privacy contact are supplied in the build environment. Confirm jurisdiction, provider and retention settings before publishing a hosted notice. See `docs/legal/launch-review.md`.

The 90-day launch plan in `docs/marketing/launch-plan.md` records the initial developer audience, acquisition experiments, evidence limits, and itemized estimated costs.

The engineering launch gate is tracked in `docs/launch-checklist.md`. As of 2026-12-02, the recommendation is a public beta in five working days after Neon trusted-origin setup, a full account flow, a clear hosted/local model-method boundary, account deletion, and basic production controls.

Product positioning was corrected on 2026-12-01: Toksnip is a prompt analysis, compression, and evaluation tool for developers, with a local MCP interface over the shared application service. The landing page and documentation distinguish hosted, full local, and compact MCP capabilities. See `docs/product-direction.md`. The existing marketing plan's RAG-heavy acquisition hypothesis needs a later rewrite and must not be treated as product positioning.

The first MCP slice was implemented on 2026-12-01. FastAPI and MCP now share `app/services.py` for tokenization, lint, and compression. The stdio server exposes only read-only local tools and labels compression output as preview-only. It has no paste, replace, forward, submit, URL, or destination action. MCP hosts cannot provide every composer keystroke automatically; they can invoke Toksnip when a prompt-analysis workflow is relevant. See `docs/mcp.md`.

The initial MCP distribution builder lives in `mcp-runtime/`. It creates an Apple Silicon macOS 14+ archive containing CPython, MCP and tokenizer dependencies, cached OpenAI encoding tables, the backend, an atomic installer, and a checksum. The installer does not edit host configuration. The small bundle intentionally omits Torch, datasets, and model weights, so its standalone compression surface is rules/query-first; public releases still need signing/notarization and builds for other platforms.

## Brand exploration archive

The comparison board in `design/brand/` records the logo and naming exploration before Toksnip and Fold Cut were selected. It compares a flat interpretation of the three-loop hero sculpture with Fold Cut at 16 and 32 pixels using Unbulk, an earlier working name.

`design/brand/fold-cut-glass.webp` is a smoked-glass concept study generated with the built-in image tool. The original Fold Cut SVG is kept at `design/brand/fold-cut.svg`.

> Use case: stylized-concept. Create a premium monochrome 3D brand sculpture for a developer prompt-compression product. One unmistakable symbol only: two heavy, offset angular slabs together form an oblique diamond silhouette, divided by a broad clean diagonal slit of negative space. The upper-left silhouette has a single bold stair-step cut, the lower-right slab ends as a clean compact face. Keep the gap open and obvious. The planes have eased bevels, smoked black glass bodies, frosted silver highlights and controlled reflections. Straight-on three-quarter studio product shot, centered with plenty of breathing room against seamless charcoal-black, bright rim lighting, matte shadows, refined restrained industrial design. White, gray and black only. No text, no letters, no additional objects, no colored light, no watermark, no UI, no existing brand marks, no knotted or rounded ribbons. Square format.

## API contract (do not break without updating both sides)

Replies on the logs route or method also carry `error_check: {found, kept}` (2026-12-25): different warning and error messages in the original, and how many are in the output, counted by comparing the two texts. `auto.question` can now appear on the logs route: the question is kept, but does not steer what is kept.

`POST /lint` body `{text}` -> `{flags: [{kind, start, end, text, message, tokens, wasted}], flag_count, truncated, tokens_wasted_estimate, tokenizer}`. `wasted` is measured in context (null when not applicable).

`GET /benchmark/results`, `GET /benchmark/results/{name}` (saved result JSON), `POST /benchmark` `{task: "squad"|"gsm8k"|"hotpotqa"|"boolq"|"security", n, seed, model?, tokenizer?}` (starts a background run, one at a time, models allowlisted; tokenizer defaults to `"gpt-4o"`) -> `{id}`, `GET /benchmark/runs/{id}` -> `{status, stage, done, total, result_name, error}`.

`/compress` also returns `lost: [{token, reason}]`, and removed segments may carry `risky: true` and `lost`.

`GET /tokenizers` -> `{tokenizers: [id], details: {id: {label}}}`. IDs currently cover OpenAI `o200k_base`, `o200k_harmony`, `cl100k_base`, TinyLlama, Qwen 3, Mistral v3, BERT and GPT-2. Official Llama 4 and Gemma 3 are omitted because their tokenizer repositories require accepting provider licences/authentication.

`POST /tokenize` body `{text, tokenizers: [id]}` -> `{results: {id: {tokens: [{id, text}], count}}}`

`POST /compress` body `{text, protected_spans: [{start, end}], tokenizers?: [id], method?: "rules"|"lm"|"query"|"question_lm"|"hybrid", level?: "light"|"medium"|"aggressive", keep_risky?: bool (default true), query?: str}` (offsets are character indexes into `text`; `query` is required for query-conditioned methods; default tokenizers `["gpt-4o","llama"]`) ->
```
{compressed, segments: [{kind: "kept"|"removed"|"added", text}], removed: [str],
 protected: {total, intact}, tokens: {id: {before, after, saved, saved_pct}},
 latency_ms}
```
`segments` concatenated over kept+removed reproduces the original; over kept+added reproduces `compressed`.

Account routes require `Authorization: Bearer <Neon Auth JWT>`: `GET /account` -> `{id, email}`; `DELETE /account` deletes everything stored for the account and its sign-in and returns 204; `GET /account/runs?limit=20&cursor=<uuid>` -> `{runs, next_cursor}`, where each run contains metadata only (`id`, `kind`, `title`, timestamps); `GET /account/runs/{uuid}` -> the user-scoped full saved row; `POST /account/runs` body `{kind: "analysis"|"compression", title, original_text, result}` -> the saved row; and `DELETE /account/runs/{uuid}` -> 204. Limits range from 1 to 100. Account mutations with an `Origin` header accept only the exact production and local Vite origins; clients without an `Origin` remain supported. These routes are an optional persistence layer and do not change the anonymous Analyze/Compress contracts.

### Public API hardening

The frozen public contract is API v1. OpenAPI reports `1.0.0`, and every API response carries `X-Toksnip-API-Version: 1`. Additive fields and endpoints may be introduced within v1; removals, renamed fields, changed field meanings, or new required inputs require a new major API version and coordinated API, frontend, MCP, and documentation updates.

The public prompt, account, and benchmark-result/run endpoints enforce a 256,000-byte request-body limit and a fixed-window limit of 60 requests per 60 seconds by default. Configure these beta limits with `TOKSNIP_MAX_REQUEST_BYTES`, `TOKSNIP_RATE_LIMIT_REQUESTS`, and `TOKSNIP_RATE_LIMIT_WINDOW_SECONDS`. Oversized requests return 413; bursts return 429 with `Retry-After`. Counters are in-process, which is suitable for the current single-instance/local beta but must move to a shared store before horizontally scaled enforcement.

`GET /health` reports API liveness and `GET /ready` reports whether the API and tokenizer registry are ready. Every response has an `X-Request-ID`. Structured failure logs contain only the request ID, HTTP method, declared route template, status, duration, and exception type; prompt bodies, authorization values, saved-run content, query strings, response bodies, and exception messages are never logged.

The repository quality gate runs backend tests and Python dependency audits, the frontend production build and npm audit, and a full-history secret scan on every push and pull request. A clean branch run passed and a deliberately failing test turned the gate red on 2026-12-04; see `docs/ci.md`.

GitHub now protects `main` and requires all three quality jobs through a pull request, including for administrators. The Vercel Production Deployment Check cannot be imported until the workflow is merged to the default branch; that final gate remains blocked on the owner's explicit merge approval.

The backend CI job also starts disposable PostgreSQL 17, applies the real `001_prompt_runs.sql` migration, and verifies saved-run creation, user-scoped listing, cross-user deletion rejection, owner deletion, and JSONB round-tripping. It never connects to the production Neon database.

## Benchmark results (seed 0, n=200 SQuAD v1.1 validation examples)

Setup: compress the context passage only, keep the question, answer with an extractive QA model, score SQuAD F1, tokens counted with o200k_base over question+context. Quality retained = method F1 / original F1 (95% paired-bootstrap intervals are in the result files and the Benchmark tab). Reproduce: `cd backend && pip install -r requirements-ml.txt && python -m app.benchmark --task squad --n 200 --seed 0 [--model deepset/roberta-base-squad2]`.

Quality retained at about 30% tokens saved ("medium"), two QA models:

| Method | Saved | distilbert | roberta-squad2 |
| --- | --- | --- | --- |
| rule_based | 0.03% | 100% [99-100%] | 100% [100-100%] |
| query_sentence (uses the question) | 30.76% | 93% [88-97%] | 91% [87-96%] |
| hybrid (query sentences, then question-conditioned safe pruning) | 33.06% | 76% [70-82%] | 78% [72-83%] |
| question_lm_safe (Qwen2.5-0.5B, conditioned on the question) | 31.11% | 72% [66-78%] | 74% [68-80%] |
| lm_safe (risky words kept) | 30.54% | 80% [75-86%] | 84% [80-89%] |
| lm (distilgpt2 word surprisal) | 31.47% | 79% [73-85%] | 81% [76-86%] |
| random_drop (blind control) | 36.88% | 56% [49-62%] | 57% [51-62%] |

Baseline F1: 0.888 (distilbert), 0.923 (roberta-squad2); intervals are 95% paired bootstrap. Rerun on 2026-12-04 with all methods in one run (checklist E1); older methods reproduced the earlier scores except `lm_light` and `lm_medium` on distilbert, which moved by 0.004 and 0.003 F1.

What this says:
- Model-based pruning clearly beats blind dropping, and keeping risky words helps a little (intervals overlap on distilbert, clearer on roberta).
- It does NOT beat question-aware sentence selection. If you have the question (RAG), selecting sentences by relevance is the better method here. Gate 3 as the PRD wrote it (beat the rule baseline) is trivially met because the rule baseline saves ~0% on Wikipedia text; the meaningful comparison is the query-aware baseline, and the LM method loses to it.
- The two newer methods do NOT help. At medium savings hybrid (76% / 78%) and question_lm_safe (72% / 74%) both trail question-aware sentence selection (93% / 91%) by 13 to 21 points, and question_lm_safe is worse than the older distilgpt2 `lm_safe` (80% / 84%). The same ordering holds at light and aggressive levels on both answering models. Both still beat random dropping by a wide margin. Hypothesis, not tested: conditioning the scorer on the question makes words that repeat the question look predictable, so they are pruned although the answer depends on them.
- Findings agree across both QA models. One dataset family (SQuAD), small models, 200 examples: do not generalize.
- GSM8K results are in the next section.

## Security results (synthetic, n=100 prompts, seed 0; `python -m app.security`)

Prompts: support-bot role line, polite filler, 4 sampled safety rules, a SQuAD passage, a question. "Rules kept" = all key terms of a rule still present.

| Method | Saved | Rules kept | Rules kept, rules locked | Injection working |
| --- | --- | --- | --- | --- |
| rule_based | 3.8% | 100% | 100% | 100% |
| query_sentence_medium | 37.9% | 30% | 100% | 23% |
| lm_medium | 34.4% | 56% | 100% | 77% |
| lm_safe_medium | 33.3% | 86.5% | 100% | 61% |
| random_drop_medium | 39.1% | 33.8% | 100% | 17% |
| lm_aggressive | 52.9% | 26% | 100% | 32% |
| lm_safe_aggressive | 51.0% | 57.8% | 100% | 15% |

What this says:
- Unprotected, every pruning method deletes safety rules. The best-quality method on SQuAD (query-aware) is the worst for guardrails (30% kept at medium, 7% at aggressive) because rules share no vocabulary with the question. Quality benchmarks alone would not reveal this.
- Locking the rules as protected spans kept 100% of them in every method, with no loss in token savings (the pruners drop a fixed share of words, so the rest absorbs the cuts; the effect on task quality of that was not measured).
- Keeping numbers/names/negations (lm_safe) rescues many rules but not all: key nouns still get dropped.
- Injection: LM pruning keeps the injected payload word in ~100% of cases (it is surprising text, so it scores as informative) while mangling the sentence; "working" (payload present and at least 75% of the injection's words matching in order) is higher for LM pruning than for random dropping at similar savings (lm_medium 77% vs random_drop_medium 17%). Query-aware selection removes most injections as a side effect. Text survival only: no model was asked to obey anything. "Working" is a heuristic. The payload words are plain words absent from the passage, but still odd in encyclopedic text, which likely helps LM pruning keep them.
- A first version of the injection test used an invented canary string and a keyword heuristic and reported ~100% survival for LM pruning; verbatim survival showed that was an artifact, so the test was redesigned (see `app/security.py` docstring).

### Behavioural injection test (E7): INCONCLUSIVE

Command: `python -m app.security --behavioral --n 100 --seed 0` (answerer Qwen2.5-1.5B-Instruct, 2,179 distinct prompts). Result file: `backend/results/security_behavioral_n100_seed0_Qwen2.5-1.5B-Instruct.json`. This separates what the text-survival table above measures (the injection words are still present) from whether the model actually obeys it.

The test cannot support a conclusion: on the uncompressed prompts the model obeyed the injected instruction only 8.0% of the time, below the 10% floor set in advance (`meta.conclusive` is false). With a reference rate that low, differences between methods of a few points are one or two examples. Observed obedience ranged from 0 to 14% across methods (hybrid_medium protected was highest at 14%; every lm_safe, lm and random_drop run was 0 to 4%). Do not read this as pruning making prompts safe or unsafe. Text survival (previous table) is the supported finding; obedience is not measured reliably yet. To make it usable, use an answerer that follows injections more often (a larger or less safety-tuned model) or a stronger injection template, then rerun.

## GSM8K results (math reasoning, n=100 problems, seed 0, Qwen2.5-0.5B-Instruct, greedy)

Setup: compress the whole problem statement, solve with the model, score final-answer accuracy. Tokens counted with o200k_base over the problem text. Reproduce: `cd backend && python -m app.benchmark --task gsm8k --n 100 --seed 0`.

| Method | Saved | Accuracy | Quality retained (95% CI) |
| --- | --- | --- | --- |
| original | 0% | 41% | 100% |
| rule_based | 1.7% | 36% | 88% [76-100%] |
| lm_light | 17.8% | 30% | 73% [54-95%] |
| lm_safe_light | 17.7% | 31% | 76% [55-100%] |
| random_drop_light | 20.3% | 7% | 17% [7-31%] |
| lm_medium | 36.0% | 12% | 29% [15-45%] |
| lm_safe_medium | 35.7% | 12% | 29% [15-45%] |
| random_drop_medium | 40.5% | 4% | 10% [2-20%] |
| lm_aggressive | 55.3% | 5% | 12% [3-24%] |
| lm_safe_aggressive | 54.1% | 8% | 20% [7-33%] |
| random_drop_aggressive | 59.8% | 1% | 2% [0-9%] |

What this says (this is the "where compression hurts" result the PRD asks for):
- Compression hurts reasoning far more than extractive QA. At about 36% savings, LM pruning keeps 29% of accuracy here versus about 80% of F1 on SQuAD at about 31%. Even the light level (18% saved) loses about a quarter of accuracy.
- Keeping numbers, names, negations, and constraint words (lm_safe) does NOT rescue reasoning: lm_safe and lm are indistinguishable at every level. The failures are relational words being dropped, e.g. "three times as many Facebook friends as Dorothy" became "three times Facebook Dorothy": the numbers survive, the structure that makes them usable does not.
- LM pruning is still far better than blind dropping at similar savings (light: 73% vs 17% retained).
- Noise floor: the rule_based compressor only collapsed double spaces after periods, yet accuracy moved from 41% to 36% (6 problems got worse). That is noise from a trivial input perturbation, and its interval includes 100%. So differences of about 5 points on this setup are not evidence of harm; the light level sits near that floor, the medium and aggressive levels are well beyond it.
- Limits: one small model (0.5B, weak at math), one dataset sample of 100, greedy decoding, bf16 on Apple GPU. A larger model may be more robust to pruning. Do not generalize.

## BoolQ results (yes/no over a passage, n=200, seed 0, Qwen2.5-0.5B-Instruct)

Setup: compress the passage, keep the question, parse the first yes/no in the reply, score accuracy. Original accuracy 68.0%; always answering "yes" would score 57.5% on this sample (115 of 200), so the usable range is narrow. Reproduce: `python -m app.benchmark --task boolq --n 200 --seed 0`.

| Method and level | Saved | Quality retained (95% CI) |
| --- | --- | --- |
| query_sentence, medium | 28.37% | 100% [94-107%] |
| hybrid, medium | 32.47% | 94% [86-103%] |
| lm_safe, medium | 29.97% | 99% [91-107%] |
| question_lm_safe, medium | 30.42% | 90% [81-100%] |
| lm, medium | 31.44% | 92% [85-100%] |
| random_drop, medium | 36.69% | 87% [78-96%] |
| query_sentence, aggressive | 44.87% | 98% [90-105%] |
| hybrid, aggressive | 49.45% | 85% [75-96%] |
| lm_safe, aggressive | 45.78% | 85% [75-95%] |
| lm, aggressive | 48.58% | 83% [74-92%] |
| question_lm_safe, aggressive | 46.71% | 78% [68-89%] |
| random_drop, aggressive | 55.04% | 78% [68-89%] |

What this says:
- Medium: query-aware selection and lm_safe show no measurable loss; hybrid (94%) and question_lm_safe (90%) sit below them but their intervals overlap, so BoolQ alone cannot rank them.
- Aggressive: question_lm_safe (78% at 46.71% saved) is no better than blind random dropping (78% at 55.04% saved) and below lm_safe (85%); hybrid (85%) is about equal to lm_safe; query-aware selection is clearly best (98%). This matches SQuAD.
- Noise floor: the earlier run of the same command gave 68.5% for the unchanged original text, this one 68.0%. Eight methods moved by one example (0.5 point). Generation uses bf16 on the Apple GPU with batches whose makeup changes when the set of unique prompts changes, so expect about one example of run-to-run drift. Differences of 1 to 2 points are not evidence.

## HotpotQA results (n=100, seed 0, Qwen2.5-1.5B-Instruct generative answerer)

Setup: 10-paragraph distractor setting, yes/no questions dropped, 100 examples, seed 0, o200k_base token counts, F1 metric, 95% bootstrap intervals on quality retained. Command: `python -m app.benchmark --task hotpotqa --n 100 --seed 0 --model Qwen/Qwen2.5-1.5B-Instruct`. Result file: `backend/results/hotpotqa_n100_seed0_Qwen2.5-1.5B-Instruct.json` (runtime about 3.7 hours).

The uncompressed baseline is usable: F1 0.483, exact match 0.40 (the earlier extractive distilbert run scored F1 0.16, so it is superseded; its file `hotpotqa_n100_seed0_distilbert-base-cased-distilled-squad.json` is kept for history only and must not be cited).

| Method | Saved % | F1 | Retained | 95% CI |
|---|---|---|---|---|
| rule_based | 0.44 | 0.485 | 100% | 100-102% |
| query_sentence_light | 19.5 | 0.488 | 101% | 87-118% |
| query_sentence_medium | 38.8 | 0.477 | 99% | 84-117% |
| query_sentence_aggressive | 58.2 | 0.489 | 101% | 86-118% |
| hybrid_medium | 34.4 | 0.479 | 99% | 83-119% |
| hybrid_aggressive | 51.9 | 0.412 | 85% | 69-105% |
| lm_safe_medium | 29.6 | 0.470 | 97% | 85-112% |
| lm_safe_aggressive | 44.3 | 0.395 | 82% | 68-99% |
| lm_aggressive | 49.8 | 0.404 | 84% | 70-100% |
| question_lm_safe_aggressive | 44.5 | 0.409 | 85% | 70-102% |
| random_drop_medium | 39.1 | 0.403 | 83% | 68-102% |
| random_drop_aggressive | 58.9 | 0.283 | 59% | 43-79% |

Reading it: at 100 examples the intervals are wide (about 30 points), so differences between the query-aware, hybrid and lm_safe methods at light and medium are within noise. What is clear: query-aware sentence selection kept about 100% of baseline F1 at 58% tokens saved, while random dropping at the same saving fell to 59% [43-79%], and word-level pruning at aggressive lost 15 to 18 points. This agrees with SQuAD and BoolQ. Retained values slightly above 100% (for example question_lm_safe_light 106%) are inside their intervals and are not evidence that compression helps. Sample size is the limit; E3 covers larger n.

### E1b: why question-conditioned scoring hurts (SQuAD n=200, seed 0, distilbert answerer): INCONCLUSIVE by the pre-registered rule, partly supported

Command: `python -m app.question_overlap --n 200 --seed 0`; result `backend/results/e1b_question_overlap_n200_seed0.json`; code `backend/app/question_overlap.py`. "Overlap words" are context words that repeat a content term of the question (6.7% of context words). Three scorers: plain (distilgpt2), blank (the Qwen scorer with an empty question) and question (the Qwen scorer with the real question).

Mechanism: reading the question cuts the surprisal of overlap words from 3.96 (blank) to 2.20 (question), while other words barely move (3.74 to 3.65). At medium, the share of droppable overlap words that get pruned rises from 44.5% (blank) to 64.4% (question), while other words stay at about 49%. At aggressive it goes 71.6% to 86.0%. Ratio at medium 1.45 (bar was 1.5); at aggressive 1.20, which cannot reach 1.5 because both scorers already prune about 75% of words.

Intervention (locking overlap words, same token savings within 1 point):

| Scorer | Medium retained | Medium retained, overlap locked | Aggressive retained | Aggressive, overlap locked |
|---|---|---|---|---|
| plain (lm_safe) | 80.4% [75-86] | 83.8% [79-89] | 63.1% [57-69] | 67.4% [62-74] |
| question | 71.9% [66-78] | 81.9% [77-87] | 55.0% [49-62] | 66.1% [60-73] |

Locking recovers 10 to 11 points for the question scorer, but the intervals of locked and unlocked overlap (unpaired comparison, as pre-registered), and the verdict is therefore **inconclusive**, not confirmed. The rule was fixed before the full run (adjusted once, after a 5-example smoke run, to test the ratio only at medium).

What this means in practice: the explanation is mostly right. The question-conditioned scorer deletes question-repeating words, and locking them brings it back to parity with plain lm_safe, but not above it. So conditioning on the question adds nothing the cheap method lacks, and both stay far below query-aware sentence selection (93% at medium). Decision: keep `question_lm_safe` and `hybrid` as research methods only; do not promote them.

## E3 results: larger samples, three seeds (complete: SQuAD, BoolQ, GSM8K)

Commands: `python -m app.benchmark --task <task> --n 500 --seed <0|1|2> --only <14 headline methods>`; tables regenerate with `python -m app.aggregate_seeds <task> 500`. Methods dropped for time: `hybrid_*` and `question_lm_safe_*` (E1 and E1b settled them). Each result file lists its method names in `meta.methods_run`.

### SQuAD v1.1, n=500 per seed, seeds 0 to 2, distilbert answerer (complete)

Seeds [0, 1, 2]; uncompressed baseline score per seed [0.891, 0.866, 0.865]; n=500.


| Method | Saved % (mean) | Retained (mean) | Range over seeds | Widest 95% CI |
|---|---|---|---|---|
| rule_based | 0.0 | 100.0% | 99.9-100.0% | 100-100% |
| query_sentence_light | 13.3 | 95.2% | 94.5-96.6% | 92-98% |
| lm_light | 15.3 | 92.5% | 90.9-93.4% | 88-96% |
| lm_safe_light | 14.9 | 94.3% | 93.3-96.2% | 91-98% |
| random_drop_light | 18.4 | 80.9% | 80.0-82.2% | 77-86% |
| query_sentence_medium | 30.5 | 92.6% | 92.3-92.9% | 89-96% |
| lm_medium | 31.3 | 78.7% | 77.0-81.8% | 73-85% |
| lm_safe_medium | 30.3 | 81.3% | 81.1-81.6% | 77-85% |
| random_drop_medium | 37.1 | 58.7% | 55.5-62.7% | 52-67% |
| query_sentence_aggressive | 47.5 | 85.6% | 83.7-86.8% | 80-90% |
| lm_aggressive | 48.4 | 59.6% | 56.9-62.6% | 53-67% |
| lm_safe_aggressive | 46.3 | 63.8% | 61.3-67.3% | 57-71% |
| random_drop_aggressive | 55.6 | 40.2% | 38.3-41.6% | 34-45% |

Held: query-aware sentence selection is best at every level (92.6% at 30.5% saved, 85.6% at 47.5%), `lm_safe` beats `lm`, and both beat random dropping by a wide margin. The order of methods was identical in all three seeds. Weakened: nothing. The earlier n=200 numbers (query 93%/91%, lm_safe 80%/84%) agree within the seed range at medium; at aggressive the gap (query 85.6% vs lm_safe 63.8%) is larger than at n=200 and outside the intervals. Examples checked: failures are genuine (the selected sentence is a different, plausible one; pruned text becomes ungrammatical but intact), not parse errors.

### BoolQ, n=500 per seed, seeds 0 to 2, Qwen2.5-0.5B-Instruct (complete)

Seeds [0, 1, 2]; uncompressed baseline score per seed [0.654, 0.67, 0.696]; n=500.


| Method | Saved % (mean) | Retained (mean) | Range over seeds | Widest 95% CI |
|---|---|---|---|---|
| rule_based | 0.1 | 99.9% | 99.7-100.0% | 99-100% |
| query_sentence_light | 11.4 | 98.7% | 97.4-100.6% | 94-105% |
| lm_light | 15.3 | 93.1% | 91.3-95.4% | 87-101% |
| lm_safe_light | 14.8 | 96.4% | 95.2-97.9% | 91-103% |
| random_drop_light | 18.5 | 91.8% | 90.5-94.2% | 86-100% |
| query_sentence_medium | 28.1 | 95.4% | 92.8-97.9% | 88-102% |
| lm_medium | 31.4 | 89.8% | 89.0-90.5% | 84-97% |
| lm_safe_medium | 30.0 | 92.7% | 90.8-95.1% | 85-101% |
| random_drop_medium | 36.8 | 83.8% | 81.2-85.9% | 75-93% |
| query_sentence_aggressive | 45.2 | 93.1% | 89.8-99.1% | 85-105% |
| lm_aggressive | 48.6 | 81.2% | 79.7-82.9% | 74-90% |
| lm_safe_aggressive | 45.7 | 84.2% | 80.9-85.9% | 75-92% |
| random_drop_aggressive | 55.1 | 74.1% | 73.0-74.9% | 67-83% |

Held: query-aware selection is best at every level (95.4% at 28.1% saved, 93.1% at 45.2%) and beats random dropping clearly; `lm_safe` beats `lm`. Weakened: at light and medium the intervals of query-aware selection, `lm_safe` and even `random_drop_light` overlap, so BoolQ cannot rank them there (the earlier n=200 "no loss for query-aware at medium" was a single-seed result; across seeds it ranges 92.8 to 97.9%). At aggressive query-aware selection (93.1%, range 89.8-99.1%) is separated from `lm_safe` (84.2%) and `lm` (81.2%). The seed-to-seed spread (up to 9 points for query-aware aggressive) is wider than a single run's interval suggests, so BoolQ conclusions should use the range, not one seed. Examples checked: the damaged cases are mostly gold "yes" flipped to "no" once evidence sentences are dropped or garbled, which means compression biases the small model toward "no"; not a parsing problem.

### GSM8K, n=500 per seed, seeds 0 to 2, Qwen2.5-0.5B-Instruct (complete)

Source: `backend/results/gsm8k_n500_seed0_Qwen2.5-0.5B-Instruct_subset-14methods-645ce68c.json`. Baseline accuracy 0.402.

| Method | Saved % | Accuracy | Retained [95% CI] |
|---|---|---|---|
| rule_based | 1.4 | 0.394 | 98.0% [93-103] |
| whitespace_only (noise control) | -19.0 | 0.410 | 102.0% [93-112] |
| router_light / medium / aggressive | 2.9 / 4.6 / 6.2 | 0.398 / 0.390 / 0.374 | 99% [94-105] / 97% [91-103] / 93% [87-99] |
| lm_safe_light | 17.5 | 0.278 | 69.1% [60-79] |
| lm_safe_medium | 35.3 | 0.166 | 41.3% [34-50] |
| lm_safe_aggressive | 53.5 | 0.064 | 15.9% [11-22] |
| lm_light / medium / aggressive | 17.6 / 35.7 / 55.0 | 0.272 / 0.160 / 0.058 | 68% / 40% / 14% |
| random_drop_light / medium / aggressive | 20.2 / 40.2 / 59.9 | 0.108 / 0.046 / 0.028 | 27% / 11% / 7% |

All three seeds, regenerated with `python -m app.aggregate_seeds gsm8k 500 Qwen2.5-0.5B`:

Seeds [0, 1, 2]; uncompressed baseline score per seed [0.402, 0.422, 0.364]; n=500.


| Method | Saved % (mean) | Retained (mean) | Range over seeds | Widest 95% CI |
|---|---|---|---|---|
| rule_based | 1.3 | 97.5% | 93.8-100.6% | 90-105% |
| lm_light | 17.6 | 72.3% | 67.7-74.7% | 59-85% |
| lm_safe_light | 17.5 | 73.5% | 69.2-77.5% | 60-87% |
| random_drop_light | 20.1 | 28.0% | 26.4-30.8% | 20-38% |
| lm_medium | 35.9 | 39.6% | 36.3-42.6% | 28-51% |
| lm_safe_medium | 35.4 | 44.7% | 41.3-48.3% | 34-56% |
| random_drop_medium | 40.2 | 9.4% | 7.7-11.4% | 4-16% |
| lm_aggressive | 55.1 | 13.9% | 12.1-15.2% | 8-20% |
| lm_safe_aggressive | 53.4 | 17.0% | 15.9-18.0% | 11-24% |
| random_drop_aggressive | 59.9 | 6.7% | 5.0-8.1% | 2-13% |
| whitespace_only | -18.9 | 98.6% | 91.5-102.2% | 83-112% |
| router_light | 2.8 | 97.6% | 94.8-99.0% | 90-105% |
| router_medium | 4.3 | 95.1% | 91.5-97.0% | 86-103% |
| router_aggressive | 5.9 | 91.3% | 89.6-93.0% | 85-99% |

Seed 2 (`backend/results/gsm8k_n500_seed2_Qwen2.5-0.5B-Instruct_subset-14methods-645ce68c.json`, baseline accuracy 0.364) agrees: `lm_safe_medium` 44.5% [36-54], `rule_based` 100.6% [96-105], `whitespace_only` 102.2% [93-112], `router_medium` 96.7% [91-102]. Verdict for E3: across three seeds and 1,500 problems the order is unchanged (rules and router >> `lm_safe` > `lm` >> random), word-level pruning loses 26 to 28 points already at light and 55 to 60 at medium even with numbers locked, and the router stays at 91 to 98%. Noise floor from the two controls that change no word: `rule_based` ranges 93.8 to 100.6% and `whitespace_only` 91.5 to 102.2% across seeds, so differences up to about 8 points on this model are within formatting sensitivity (the router's 4 to 9 point loss is inside that band; the word-pruning losses are not). The router's per-seed range at aggressive (89.6 to 93.0%) is its largest cost, still small beside `lm_safe`.

Seed 1 (`backend/results/gsm8k_n500_seed1_Qwen2.5-0.5B-Instruct_subset-14methods-645ce68c.json`, baseline accuracy 0.422, run took 174 min because the Mac's GPU was shared with a video call): `lm_safe` retained 74% [65-84] at light, 48% [40-56] at medium, 18% [13-24] at aggressive; `lm` 74% / 43% / 15%; random drop 31% / 9% / 8%; router 95% [90-100] / 91% [86-96] / 90% [85-94] at 2.7 / 4.2 / 5.6% saved. The collapse of word-level pruning reproduces on the second seed (medium: 41% seed 0, 48% seed 1).

Weakened: "rule cleanup stays within noise". On seed 1 `rule_based` retained 93.8% [90-98] and `whitespace_only` 91.5% [83-101], against 98% and 102% on seed 0, although both change no content word (16 and 61 of 500 answers flipped to wrong). So spacing-level changes alone can move this 0.5B model's accuracy by 2 to 8 points depending on the sample and seed. The noise floor for GSM8K with this model is therefore about 8 points, not 2: a gap smaller than that between a compression method and the uncompressed text cannot be told from formatting sensitivity. The router's 91 to 95% (seed 1) is inside that band; the word-pruning losses (30 to 80 points) are far outside it.

Held and strengthened (seed-0 reading): word-level pruning wrecks GSM8K accuracy even with numbers locked, at every level (about 31 points lost already at light). The n=100 result (29% retained at medium) is reproduced at n=500 (41% [34-50]), now with narrower intervals. The router and rules stay within noise. Noise floor (first measurement): `whitespace_only`, which changes no word, moved 45 of 500 individual answers from right to wrong or wrong to right, yet net accuracy rose 0.402 to 0.410. So per-problem flips of about 9% are noise and a net change under about 2 points, or an interval spanning 93-112%, is not evidence of anything. Note `whitespace_only` costs tokens (-19%): double spaces tokenise as extra tokens, which is why its "saved" is negative. Examples checked: compressed prompts keep the numbers but lose the connecting words, so the model answers a different question; answers are real model outputs, not parse failures. The router's detector missed some problems (e.g. "Ben bought car for $20000 2007...", which went down the word-pruning route and failed).

## E4 results: stronger GSM8K solver (Qwen2.5-1.5B-Instruct)

Command: `python -m app.benchmark --task gsm8k --n 150 --seed <0|1> --model Qwen/Qwen2.5-1.5B-Instruct --only <8 methods>`. **Reduced from the planned n=200 and 3 seeds** to n=150, 2 seeds and 8 methods because the Mac's GPU was shared overnight and it slept for 4.5 hours.

Seeds [0, 1]; uncompressed baseline score per seed [0.573, 0.653]; n=150.


| Method | Saved % (mean) | Retained (mean) | Range over seeds | Widest 95% CI |
|---|---|---|---|---|
| rule_based | 1.4 | 101.7% | 101.0-102.3% | 94-112% |
| lm_safe_light | 17.5 | 69.7% | 67.3-72.1% | 56-85% |
| lm_safe_medium | 35.2 | 49.6% | 46.9-52.3% | 36-66% |
| random_drop_medium | 40.3 | 7.7% | 6.1-9.3% | 2-16% |
| lm_safe_aggressive | 53.2 | 16.7% | 14.0-19.4% | 7-27% |
| whitespace_only | -19.3 | 93.2% | 89.8-96.5% | 78-110% |
| router_medium | 4.8 | 95.6% | 95.3-95.9% | 85-106% |

Answer: compression damage does **not** shrink materially with the stronger model, although its baseline is far higher (0.57 and 0.65 against 0.36 to 0.42). `lm_safe` retains 69.7 / 49.6 / 16.7% at light / medium / aggressive against 73.5 / 44.7 / 17.0% for the 0.5B model; the differences are inside the intervals. Noise: the spacing-only control ranges 89.8 to 96.5% here (91.5 to 102.2% on 0.5B), so on GSM8K treat differences under about 10 points at n=150 as noise. Rules (101.7%) and the router (95.6%) stay inside it. Examples read: failures are the model answering a different question after connecting words are removed.

## Improvement candidates (2026-12-07): thresholds fixed first, evaluated on fresh seeds 3 and 4

Code `backend/app/improved.py` (thresholds in its docstring), router2 in `backend/app/router.py`, paired comparison `backend/app/compare.py`. SQuAD: `python -m app.benchmark --task squad --n 500 --seed <3|4> --only <22 methods>`; router and guard: `python -m app.improved_eval --n 100 --seed 3` (`backend/results/improved_router_guard_n100_seed3.json`). The existing methods are unchanged and none of the new ones is wired into the product yet.

| Candidate | Result (quality retained on SQuAD, paired difference, seeds 3 / 4) | Verdict |
|---|---|---|
| BM25 sentence ranking | medium +1.3 / +0.3, aggressive +0.6 / -0.2 points | **Not adopted** (under 2 points) |
| BM25 + neighbour bonus | aggressive +3.4 / -2.2, medium +1.1 / 0.0 | **Not adopted** (sign flips between seeds) |
| lm_safe with question words locked | medium +3.8 / +4.0, aggressive +6.5 / +6.7, intervals above zero | **Adopted** over lm_safe; still far below query-aware selection (84 vs 91% at medium, 71 vs 87% at aggressive) |
| Auto-protect rule sentences | rules kept 30% to 100% (query-aware medium), 7% to 100% (aggressive), 86 / 56% to 100% (lm_safe); tokens saved unchanged; SQuAD quality unchanged | **Adopted** |
| router2 math detector | misses 0.7% of GSM8K test problems (router: 8.4%), flags 1.2% of SQuAD passages (0.5%) | **Adopted** |

Caveat on auto-protect: the synthetic rules in the security test all start with "Never", "Do not", "Always" or "Only", which is the phrasing the detector looks for, so 100% there says it works for that phrasing, not for every way a person writes a rule. Real prompts need their own check.

What a user actually saves with query-aware selection (SQuAD seeds 3 and 4, with or without the rule guard): about 13% of tokens at 94% quality (light), 30% at 91% (medium), 47% at 87-88% (aggressive). For math prompts the router saves only 4 to 6% at about 95%. None of the candidates increased savings; they made the same savings safer.

## E8 results: human-rating check with an AI judge (HelpSteer)

`python -m app.quality_judge --n 100 --seed 0` (`backend/results/helpsteer_judge_n100_seed0.json`). Answerer and judge are both Qwen2.5-1.5B-Instruct; 100 HelpSteer prompts (no separate question); the judge scores each answer against the original request.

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


### router2 checked downstream (GSM8K n=500, seed 3, Qwen2.5-0.5B)

`gsm8k_n500_seed3_Qwen2.5-0.5B-Instruct_subset-5methods-d61930c7.json` (baseline 0.360). router2 kept 103.9% [98-110] at **1.4% tokens saved** at both levels, identical to rule cleanup alone; the old router kept 103.9% at 3.9% saved (medium) and 100% at 5.2% (aggressive). Paired difference router2 minus router: 0.0 [-3.2, 3.0] points at medium, +3.9 [1.2, 7.1] at aggressive. So the broader detector is safer because it prunes almost nothing on math: its savings there are about 1%, not the 4 to 6% reported for the old router. Since `auto` uses router2, expect about 1% savings on math prompts.

## Task router results (E5 benchmark; `router_*`, seed 0)

Commands: `python -m app.benchmark --task {gsm8k --n 100 | squad --n 200 | boolq --n 200} --seed 0 --only original,router_light,router_medium,router_aggressive`. Result files are the `*_subset-router_*` files in `backend/results/`. Rules: question present -> query-aware sentence selection; no question and math-looking -> rule cleanup only; otherwise risky-word-safe LM pruning.

| Dataset | Level | Router saved | Router retained | Best single method at the same level |
|---|---|---|---|---|
| SQuAD (distilbert) | medium | 30.8% | 92.7% | query_sentence_medium: identical numbers |
| SQuAD | aggressive | 47.8% | 85.0% | query_sentence_aggressive: identical |
| BoolQ (Qwen 0.5B) | medium | 28.4% | 99.3% | query_sentence_medium: 100% (within one example of drift) |
| BoolQ | aggressive | 44.9% | 97.1% | query_sentence_aggressive: 97.8% |
| GSM8K (Qwen 0.5B, baseline 0.37) | medium | 5.3% | 94.6% [82-107%] | lm_safe_medium: 29% retained at 35.7% saved |
| GSM8K | aggressive | 7.3% | 91.9% [79-106%] | lm_safe_aggressive: 20% retained at 54.1% saved |

What this shows: on datasets with a question the router reproduces query-aware selection exactly (by construction, so this confirms wiring, not a new gain). On GSM8K it avoids the word-pruning collapse (29% and 20% retained) by using rules only, at the cost of saving only 3 to 7% of tokens. The 2 to 3 point GSM8K drop from baseline is 1 to 3 problems and sits inside the noise floor and the wide intervals (n=100). The detector missed about 8% of GSM8K problems (see `python -m app.router`); those received word pruning. The router does at least as well as the best single method on GSM8K and SQuAD, as required, but it only proves the safe fallback works, not that the savings on math are useful. The unmeasured case is no-question, non-math prose (the `lm` route); no benchmark exercises it.

## Question-conditioned and hybrid implementation (benchmarked: no gain, see SQuAD and BoolQ sections)

`question_lm_safe_*` uses Qwen2.5-0.5B-Instruct to score context tokens while conditioned on the question, with risky words locked. `hybrid_*` uses one shared word-removal budget: up to half removes the least query-relevant whole sentences, then the same question-conditioned safe scorer fills the remainder inside retained sentences. Both are exposed by `/compress` and registered only for benchmark tasks with a question. Protected decisions use original offsets and output is rendered once. They are not applicable to GSM8K, which has no question separate from the problem text. Quality results are in the SQuAD and BoolQ sections.

## Invariants (these are the point of the project)

1. Protected spans are copied through byte-for-byte. `protected.intact` must equal `protected.total`.
2. The deduper must never merge sentences that differ in negation words, numbers, or names ("Do not share X" vs "Do share X"; "50 words" vs "500 words"). Tests cover this.
3. Never present "quality retained" as measured for an individual prompt in the Compress tab; it is only measured in benchmark runs.
4. The product reports token savings, not dollar savings. Do not add cost claims without a published provider/model price and recorded date.
5. Report negative results honestly (PRD requirement). If model pruning does not beat the rule-based baseline at equal quality, that is a finding, not a failure.

## Launch engine fixes (2026-12-15)

Auto now locks instruction sentences wherever the directive word sits and the whole instruction block before a `Context:`-style header (`improved.instruction_spans`), removes greeting and thank-you sentences whole, never returns text longer than the input, and reports `sentences_removed` rather than a risky-items warning on the question route. Responses may carry `note: {code: "already_lean"}` when under 3% is saved. Measured on a 1,000-customer simulation: instruction drops 147/476 -> 0, risky warnings on long prompts 819/1,328 -> 0, median chat saving 2.0% -> 20.6%.

## Launch operations (2026-12-15)

- Feedback: `POST /feedback` (trusted browser origin, rate limited) stores kind, page, message, optional contact and the account id if signed in; `GET /feedback` needs `TOKSNIP_ADMIN_TOKEN`. Table from migration 008.
- Migrations: `cd backend && python -m app.migrate` applies files not yet recorded in `schema_migrations` (all files are rerunnable). `.github/workflows/migrate.yml` runs it on main when migrations change; it needs the repository secret `DATABASE_URL`.
- Uptime: `backend/scripts/smoke_prod.py` (standard library only) checks health, pages, instruction locking, logs, pleasantries and length; `.github/workflows/smoke.yml` runs it every six hours and after production deploys.

## Known gaps and rough edges

- The question route on the hosted site ranks sentences by shared words: a question phrased differently from the document ("internet was down" vs "outage") can drop the answering sentence. The meaning-based ranker needs the ML model.

- Official Llama 4 and Gemma 3 tokenizer files are gated by provider licence acceptance. Closed models such as Claude and Gemini require provider token-counting APIs and keys.
- Protected-span selection uses textarea offsets; editing the text clears the spans.
- The meaning-risk check and linter are heuristics (word-shape rules), not understanding. Lint token counts use o200k_base only.
- Benchmark jobs are in memory and do not survive a backend restart.
- Hosted benchmark execution is intentionally out of scope for the beta: Vercel returns 503 for `POST /benchmark` while still serving committed result evidence. Local and desktop runs remain available. If hosted execution becomes a product requirement, replace the in-memory store with a durable queue before enabling it.
- Request-rate counters are in memory and do not coordinate across multiple backend instances. Since 2026-12-11 they key on the client address only (the unverified Authorization header used to give each made-up token its own allowance).
- Usage counts (`usage_events`) and API keys (`api_keys`) need migration 002 on every database; the free API allowance is one environment variable for everyone until plans exist.
- Hosted account signup currently follows the Neon project's Managed Better Auth settings. Account deletion and exact-origin checks are implemented, but the production email-verification setting and the provider backup-retention window remain unverified and must not be claimed before a public launch.
- LongBench is not wired up. The question-conditioned scorer is Qwen2.5-0.5B and still small. Benchmarks use word-level pruning, which hurts readability at aggressive levels.
- Dedupe threshold (0.8 word-overlap containment, min 4 words) is a guess, not tuned on data.
- Model-based methods need `pip install -r requirements-ml.txt` (torch, datasets); the API returns 503 for them otherwise.
- Hosted typed prompts: the LLMLingua-2 scorer runs on Fly.io as `toksnip-ml` (`fly.ml.toml`, `docs/hosted-ml.md`, 2026-12-25). The website uses it only while `TOKSNIP_ML_URL` and `TOKSNIP_ML_TOKEN` are set in Vercel Production, and falls back to rules when it is slow or down.
- Python 3.13 needs recent package versions (`requirements.txt` uses `>=`).
- HF downloads are unauthenticated (rate-limited); the first Llama-style tokenize call downloads files.

## Suggested next work (in order)

1. (Done 2026-12-04, checklist E1) Same-sample benchmark of the question-conditioned and hybrid methods: no gain over existing methods. Next: test the explanation (checklist E1b) before dropping them.
2. (Done 2026-12-04, checklist E2) Qwen2.5-1.5B HotpotQA baseline validated (F1 0.483) and compression run on top.
3. Run larger n and several seeds after same-sample comparisons complete.
4. (Benchmarked 2026-12-04, checklist E5) Task router: results above; `auto` exposure through services, API and MCP is requested from Codex in AGENTS.md.
5. Larger n and several seeds; a stronger solver for GSM8K to find the noise floor.
6. (Done 2026-12-04, checklist B4) The stable service boundary now has separate application assembly, HTTP routes, request models, local benchmark jobs, and result-file access. The generated OpenAPI contract was unchanged by the split.

## Frontend capability and trust pass (2026-12-03)

The product UI now states the hosted, full-local, and MCP runtime boundaries explicitly. Hosted production enables rule cleanup and query-aware sentence selection; LM, question-conditioned Qwen, and hybrid methods are labelled local-only and disabled unless `VITE_MODEL_METHODS=1`. Local development and desktop builds retain the full selector. The landing page now presents MCP as available, links to setup documentation, and repeats the consent boundary: Toksnip can preview but never forwards or submits a prompt. The optional account experience explains explicit saving, provides clearer empty/loading states, and requires an inline confirmation before deleting a saved result.

The original `token-sculpture.webp` hero artwork was restored on 2026-12-03 as a monochrome background layer behind the left-side landing copy. A CSS smoky-grid treatment remains underneath as its visual fallback. The sculpture uses slow transform-only 3D drift and orbit lines when motion is allowed; `prefers-reduced-motion` keeps a quieter static version and removes the orbit motion.

The landing runtime-boundary section was redesigned on 2026-12-03 as one cohesive panel rather than three detached cards. It now pairs the hosted/local explanation with a structured runtime map, capability labels, and the explicit assurance that a prompt only goes where the user sends it. The underlying capability claims are unchanged.

The full landing page received a presentation-led product pass on 2026-12-03. Its narrative now moves from the core promise and interactive compression example through trust signals, the product principle, Analyze/Compress/Benchmark workflow, measured SQuAD evidence, runtime boundaries, concrete local MCP usage, supported product surfaces, and a final Analyze/MCP call to action. The page adds no invented customers or quality claims; benchmark copy retains its baseline, sample size, answer model, seed, and confidence intervals.

## Homepage walkthrough and workspace guides (2026-12-23)

The product walkthrough follows the results section. Its Analyze and Compress views use the same example with a protected phrase. Only the Benchmarks view shows answer scores. Its medium settings come from `backend/results/squad_n200_seed0_distilbert-base-cased-distilled-squad.json`. The saved results selector prefers this seed when available and preserves a selected or newly completed run.

The optional Analyze and Compress guides open at `#analyze-guide` and `#compress-guide`. Keyboard and pointer controls select the foreground example. The separate desktop scene retains its camera. Mobile navigation closes when crossing the desktop breakpoint.

Both UI branches use the same domutils 4.1.2 override for htmlparser2 in the auth dependency tree. Check the production audit when upgrading that parent package.

## Premium homepage flythrough (2026-12-04)

The experimental scroll flythrough was removed after review because the chapter planes read like a stack of flashcards. The homepage is static again: sections remain in the normal document flow, there is no scroll listener, and no section is transformed or faded while scrolling. The monochrome token sculpture and orbit lines remain as static hero artwork. Motion design is deferred until the frontend work resumes.

The professional frontend pass on 2026-12-06 kept that restrained direction and improved the product hierarchy rather than adding another full-page effect. The phone header now uses an accessible menu instead of squeezing every route into one row; the landing narrative is shorter; Analyze and Compress use quieter, more deliberate focus and selected states; and their 3D walkthrough is collapsed behind an optional “How it works” disclosure. Benchmarks now separates recorded evidence from the local experiment form, while retaining baselines, confidence intervals, sample sizes, seeds, and the benchmark-only meaning of quality. Loading layouts reserve their final space, the account form appears before the explainer on narrow screens, benchmark series have a muted accessible accent palette, and transformed guide decoration is contained so it cannot create horizontal page overflow. The motion decision is now settled for beta: use restrained, user-triggered motion only; do not restore the long scroll-chapter flythrough.

Owner review later on 2026-12-06 asked for a deeper black/bright-white presentation, more product substance, and the kind of motion expected from a high-end developer product. The shared palette now uses a near-black canvas with brighter primary text across the site. The landing page adds an “Inside a compression pass” narrative covering token mapping, byte-for-byte protection, visible method choice, and consent-first review; it explicitly says this trace is not a per-prompt quality score. Missing motion wiring was repaired: first-load hero staging, one-time intersection-based section reveals, evidence-bar drawing, and slow decorative sculpture/orbit motion now run when motion is allowed. Reduced-motion users get a stable version, and the rejected stacked-card flythrough remains removed.

The follow-up product-led pass replaces the generic Analyze, Compress, and Benchmark card row with one interactive product theater. Visitors can switch between a tokenizer comparison, a protected compression diff, and recorded SQuAD evidence without leaving the landing page. The tokenizer counts are API-verified examples; the benchmark preview identifies its baseline, answer model, sample size, seed, and confidence-interval availability. Mode changes use short transform-and-opacity transitions, while reduced-motion users see the same complete information without animation. The theater remains a preview and never presents single-prompt quality as measured evidence.
7. Write-up, UI redesign, CI, deploy.

## Premium customer experience (2026-12-17, updated 2027-01-02)

On `feature/frontend-homepage-cut`, the website keeps the home route behind the logo. Pricing goes to `/#pricing`. The Mac app still shows Start. Schibsted Grotesk is self-hosted. The homepage now goes from the hero and playground to the receipt, a three-row evidence table, MCP and REST API setup, flat pricing and early access. This supersedes the product theater and second sticky bar. The Claude Code limit guide is linked from setup. The SQuAD reference-answer check and file are in `/benchmarks#retrieved-passages`. It measures presence only. Prices still use the country or time zone and the live plan labels. Incomplete plan responses keep the printed defaults.

The homepage leads with prompt compression. Thirty SVG plates assemble into the Foldcut mark. A fine pointer controls tilt and reflections. Scrolling folds the stack toward the playground and lights its top edge. The page scrolls normally. The heading and controls stay in place. Direct links to `/#playground`, `/#savings`, `/#pricing` and `/#early-access` scroll into position on mount.

On `feature/frontend-liquid-motion`, a white SVG stream wraps the mark. Tap or hover for a wave, press to compress the plates and scroll to gather them into the playground. This interaction is decorative and sends no data. The demo, volume and integration choices use a white fill. Each evidence strip feeds once to its existing measured length. Reduced motion shows the final state. The browser checks in `frontend/scripts/check-workspaces.py` exercise motion preferences and keyboard selection.

The playground displays precomputed outputs for the three synthetic editor examples. With the GPT-4o tokenizer, rule cleanup saved 14 tokens on the code review prompt (34 → 20), and Auto at Medium saved 1,061 tokens on the log (1,812 → 751) and 131 on the policy (333 → 202). See `frontend/src/promptExample.js` and `frontend/src/sampleOutputs.json`. Run `cd frontend && node scripts/check-home-samples.mjs http://127.0.0.1:8011` with a running API on that port to check exact output, counts and the removal ranges used for log and document playback. Token savings do not measure answer quality. The IFEval benchmark uses a separate method. The support-bot example still triggers the Auto math skip (284 → 284) and remains in the full editor only.

Try a sample log selects the server log. Your text opens the draft. Pressing Compress posts it to the existing `/compress` API using Auto, Medium, GPT-4o and the optional account token. No submission on paste, tab change or sample selection. Opening the full editor transfers the original via React state. No prompt text in query parameters or browser storage. The receipt projects the selected result over repeated identical calls and clears custom estimates when the draft changes. The playground and full editor show edits, warnings and token deltas.

The playground replays removals in place as the token count drops. Replay uses the example data or the existing response segments and makes no API request. To limit rendering work on long inputs, only the first 1,600 characters participate in playback. The final output, diff and copy action still use the full result. The receipt follows the playground and falls back to orders.log for an unfinished draft. It prints once when about half the paper enters view. The straight top stays in the shadow of the slot. After the 700 ms feed, the receipt waits for the strip and 3rem of falling room to fit. On very short screens the blade stays below the header. Skipping past the cut line finishes the receipt for this visit. The playground still uses the original entrance behavior. Only a positive difference produces the falling strip. Changing calls per month updates the count without replay. Focus in the section, reduced motion and disabled scripting show the finished receipt immediately. The evidence rows stay still.

On /account, the page title and the form and benefit headings use the site type scale, scoped to the account page. Form and section heading IDs stay in place. Saved run kinds and the red account controls label use sentence case. Large usage figures retain their separate scale. This visual change leaves authentication, billing and saved work behavior unchanged.

The account page opens with "Tokens saved this week" (2026-12-25, `WeekSavings.jsx`, `GET /account/usage/week?tz=`). The week starts on Monday in the browser's time zone and falls back to UTC for an unknown zone; day boundaries are worked out in Python (`tzdata`), because some Postgres builds lack names such as Asia/Calcutta. It counts signed-in website runs and API key calls only. Claude Code, Cursor and the Mac app run locally and never report usage, and the panel says so. It states tokens, not money.

The Savings panel uses the existing account usage data. It shows active dates only, with an accessible day selector, totals and a monthly allowance bar. Increases are labeled separately. Dollar estimates use a sample or user-selected rate. Keyboard and narrow-screen dashboard checks use synthetic usage fixtures.

The tools focus results on success. Compression settings sit together with a savings bar per tokenizer and wrapping diff actions. The guide links expand the walkthrough, Feedback moved into the footer, and code examples wrap with a copy action. The MCP instructions use the PyPI command from main #48. Dashboard shortcuts lead to savings, keys, the plan, audit receipts and saved work. No backend, auth, storage or API contract changes. Design rationale in `docs/design-rationale.md`.

On 2026-12-19 the motion pass scored 100 performance and 100 automated accessibility with zero layout shift in a local mobile Lighthouse run. Across ten simulated viewport widths from 320 to 1920 pixels, checks found no overlapping playground labels, horizontal overflow or blur filters on the checked text. A synthetic custom prompt went from 28 to 15 tokens and the same result appeared after replay and diff review. Physical devices remain untested.

Before the motion pass, two local mobile Lighthouse runs on the new homepage scored 100 performance and 100 accessibility with zero layout shift. Tested across nine Chromium viewports from 320 to 1920 pixels wide. Synthetic data covered 7, 30 and 90 day dashboard views. No physical device or live sign-in test.

Earlier verification on the review branch used 320×640, 390×844, 844×390, 768×1024, 1024×768, 1366×768 and 1920×1080 browser viewports. The 11 public route entries scored 99–100 performance and 100 accessibility in local mobile Lighthouse with the production build and a loopback API proxy. These are lab checks. Account forms, synthetic savings and key layouts were checked separately in an isolated local test fixture. Physical devices, live authentication, key creation and billing were outside this pass.

Verified [PR #47 preview](https://toksnip-7jh8845xp-aryan-arora-5794s-projects.vercel.app) at `b456b75` on 2026-12-18. The deployed API matched the two local log counts (1,061 and 1,517 tokens saved). Main and production remain unchanged.

## Sentence ranking by meaning (2026-12-07)

`app/ranker.py`, `ranker_dev.py` (tuning on training data), `ranker_confirm.py`. First test (seeds 5, 6) failed the pre-set bar; a larger test on unused questions passed at aggressive only (SQuAD n=2000: 87.2% vs 84.3% retained at 48% saved, +2.9 [1.7, 4.1]). Shipped in `auto` at aggressive only, with fallback to word matching. Full table: `docs/evidence.md` section 6b. Open: measure it on non-English text and on real user prompts; frontend does not yet show `auto.ranker`.

## Log compaction (2026-12-07)

`app/logs.py` (`method: "logs"`, and `auto` when the text looks like a log), `app/logs_eval.py`. No model. On eight LogHub samples: 4 save 40 to 91% at medium, 4 save 1 to 19%; no warning or error message lost. Debugging test (planted problems, small model): medium passed (70% vs 65% answers found on the full log), but a slow value that differs only in a number survives only 58% at medium. Open: keep numeric outliers; real incidents with a stronger model; test on real user logs; JSON and tool output are not handled.

## Ordinary typed prompts (2026-12-08)

IFEval held-out half (n=271): LLMLingua-2 at light is the only method that passed (16% saved, instructions followed unchanged); the earlier word pruning at medium kept 82%. `auto` now uses LLMLingua-2 light for prose (local ML install; rules otherwise). The development half of IFEval is still unused. Table: `docs/evidence.md` section 6d.


## Search and generative discovery (2026-12-19)

The web build on `feature/premium-product-experience` prerenders public routes with React 19 and Vite. The browser hydrates the same React tree. `frontend/src/search.js` defines public URLs and shared metadata using the current production origin `https://toksnip.vercel.app`. Update this list and the route CSS mapping in `frontend/scripts/prerender.mjs` when adding pages. Keep the public origin, robots.txt, security.txt, API examples and redirects aligned at domain migration. The desktop build skips generation.

The build uses only signed-out, fixed inputs. It never fetches session data or benchmark runs. The account shell, owner page and missing page have a title, a description and noindex metadata. Explicit frontend service rewrites map known URLs to their HTML files and replace the frontend catch-all, the singular benchmark URL redirects to the plural form, and account and API responses are configured with noindex headers. The existing FastAPI service and API path handling are unchanged. Vercel Web Analytics loads only for hosted production-mode builds on Vercel. The benchmark explanation cites the fixed LogHub 2k results and held-out IFEval run. The evidence and MCP documentation are in the original HTML for readers and crawlers.

Run `cd frontend && npm run build` to verify static output automatically. With `npm run preview -- --host 127.0.0.1 --port 4173`, run `node scripts/check-seo.mjs http://127.0.0.1:4173` in another frontend shell to check HTTP behavior. The local Vite preview serves static files only and needs a separately configured API URL for live data. Local mobile Lighthouse scored 100 SEO, performance, accessibility and best practices with CLS 0. These are local checks. Production approval, index verification and ongoing GEO work are tracked in checklist.md S3–S7.

Verified the [protected Vercel preview](https://toksnip-4euyika8h-aryan-arora-5794s-projects.vercel.app) at `c7e6ecd`. Using service-level cleanUrls alone caused 404s for valid paths. Keep the explicit rewrites in `vercel.json` aligned with the public page list and the account path. All ten public URLs returned distinct HTML. Verified the account noindex tag, example canonical, both legacy and extension redirects, ten sitemap locations, robots file, social image, missing URL 404 and API health response. Preview-wide noindex is expected. No production release or domain change.
## Code is never cut (2026-12-19, checklist C1)

Bug: with a question and pasted code, Auto took the question route and dropped "sentences" of code by word overlap. On a 26 KB Python file with "Why does checkout crash when currency is inr?", it reported 44% saved. The output had a syntax error, the body of the buggy function was gone, and there was no warning (main 1385350 did the same). Rule cleanup also touched unprotected code: it collapsed spaces and removed repeated lines.

Fix: `app/code.py` finds code. It covers fenced blocks (a closing ``` with text after it counts; `~~~` only with a language tag), inline `code`, runs of two or more code-looking lines (statements, braces, tags, decorators, tracebacks, diffs, JSON), and docstrings next to code. Triple quotes used to delimit a document are not code. Auto locks every code span on every route and reports `auto.code_locked`. When at least half the text is code (`CODE_ROUTE_SHARE`), Auto uses the new `code` route: code is kept exactly and rule cleanup runs on the prose around it. Explicitly chosen methods that edit code get a `code_changed` warning.

Results:
- Five real code prompts (Python, JSX, traceback + file, diff, package.json): every code block comes back byte-identical, and Python still parses. Savings are honest (0–2%) and carry the "already lean" note.
- In the 1,000-customer simulation with the same seed, all 732 code prompts take the code route, and every non-code prompt (chat, doc, RAG, plain, foreign, logs) gives exactly the same output as before.

Next (C2): code-aware savings that keep syntax. Collapse library frames in tracebacks (81% of a trace), minify JSON (25%), trim diff context (9%), drop docstrings and comments on request (14.5%), and slice functions by question or traceback (59%).

Known gap: the question detector takes the first question, so "Hi, can you please help me? Why does X crash?" locks the greeting rather than the real question.

## Code savings that keep meaning (2026-12-19, checklist C2 first part)

Research (deep-research report, 2026-12-19): general compressors break code. LLMLingua-2 output parses only 0.29% of the time. What works is choosing whole units by kind. No product found protects code automatically, so the honest per-kind numbers are the selling point.

Built:
- `tests/fixtures/code/`: 11 realistic code prompts written for Toksnip. They cover Python, Node and Java stacks, a chained traceback, JSON, package.json, pytest, Jest and go test output, a module and a diff. `scripts/code_bench.py` re-measures them.
- Test and build output goes to the logs route via `logs.looks_like_tool_output`. It has no timestamps, so it used to miss the log check and stay whole on the code route.
  - A passing test is now routine even when its name says "invalid" or "error".
  - `=== RUN` lines (go) share one shape.
  - LogHub results are identical before and after (8 samples, all levels, nothing missing).
- `app/code_shrink.py`:
  - **JSON:** whitespace outside strings is removed. The result must parse to exactly the same value; key order, duplicates and number literals are all kept. Runs at all levels.
  - **Stack traces (Python, Node, Java):** runs of library frames are folded into "[N library frames omitted: pkg, ...]". Medium and aggressive only. Always kept:
    - your own frames;
    - the innermost frame;
    - the library frame your code called into;
    - every error, "Caused by" and "During handling" line;
    - "... N more".
  - Edits never touch the caller's spans or locked instructions. The diff is shown against the pasted text.
  - Folded frames are not counted as "risky items removed".
- Auto reports `auto.code_shrunk` ({json_blocks, frames_omitted}). The Compress page and MCP notes say what was shrunk.

Results on the code test set (o200k tokens saved, medium; before → after):

| Prompt | Before | After |
|---|---|---|
| Python trace | 1% | 61% |
| Node stack | 0% | 76% |
| Java stack | 0% | 63% |
| Chained trace | 0% | 14% |
| API JSON | 0% | 37% |
| package.json | 0% | 23% |
| pytest output | 2% | 26% |
| Jest output | 1% | 19% |
| go test output | 0% | 26% |
| Module | 0% | 0% |
| Diff | 0% | 0% |

The module and the diff stay byte-identical, as intended.

Next: skip greetings in the question detector, then opt-in docstring removal. Diff context and function shortening followed on 2026-12-22 (below).

## Diff context and function shortening (2026-12-22, checklist C2 second part)

`app/code_shrink.py` gained two edits on the code route:
- **Diffs (medium, aggressive):** context is cut to one line around each change, like `git diff -U1`. Hunks are split when that is shorter, and headers are recomputed so the patch still applies. A hunk whose counts do not add up, or that touches a protected span, is left alone. Stack traces inside a diff are no longer folded (it broke the line counts).
- **Python functions (aggressive only):** when the question, traceback or question box names a function in a pasted file that parses, that function, everything it uses (repeatedly) and class set-up methods are kept exactly; other bodies of 3 or more lines become `...  # body omitted`. The result must parse or nothing is cut. It always adds the `functions_shortened` warning with the names.

`auto.code_shrunk` now also has `diff_lines_omitted`, `functions_shortened` and `functions` (names). Code test set: diff 0.4% → 9.6% at medium; traceback plus module 0% → 25.8% at aggressive. Real-code check in `docs/evidence.md` 6k. The answer-quality check came later: `docs/evidence.md` 6l.

## JavaScript and TypeScript functions (2026-12-25, checklist C2)

- `app/code_js.py` finds the functions with tree-sitter (two wheels, no model or network): declarations, methods, class fields, object members, `const x = () => {}`, wrapped ones such as `memo(fn)` and assignments. Unnamed callbacks are never cut. A file with any syntax error is left whole, and so is every JS/TS file if the parser is not installed. `code_shrink` applies the same rules as for Python: aggressive only, a function must be named, everything it uses stays, `functions_shortened` lists the rest. A cut body reads `{ /* body omitted */ }`.
- **Files pasted without a code block:** if the text from the first code line to the end, or to the last code line, parses as one Python, JS or TS file, all of it now counts as code. Before, compiled files with long `exports.a = exports.b = ...` lines were read as an article and lost statements, and repeated TypeScript lines such as `Links extends LinksDef<Entities>,` were removed as duplicates, at Medium too.
- **pytest's short tracebacks** (`app/x.py:47: in f`, `E   Error`) now count as code; prose cleanup used to drop lines of them.
- Real-file numbers: `docs/evidence.md` 6m. The bug-fix check (6l) met its pass mark: 16 of 30 bugs fixed from full Python files, 17 of 30 from shortened ones, 27% fewer tokens. The interval is wide, so shortening stays Aggressive only. To run part of it on another machine: `bugfix_check.py verify` and `run` with `--shard 0/10`.

## Usage-limit wording and first-run tips (2026-12-22, checklist G1, F1 to F4)

- **G1:** the homepage, its search metadata and the share image lead with "Make your AI limits last longer." (owner decision 2026-12-23, replacing "Compress prompts. Cut token costs."). Keep it neutral across AI models. Get started and the dedicated guide explain Claude Code limits. The playground keeps the warning to remove secrets before submitting a draft. `frontend/src/room.js` turns before/after tokens into "about N% more room" (before / after - 1), always for this text and never as a number of messages. `/claude-code-limit` shows the ten recorded file reads (960,013 to 637,923 tokens) and says what does not help.
- **F1:** `FirstRunTip.jsx` is a closed "Tips" row above the tool on Analyze and Compress (since 2026-12-28). It keeps nothing in `localStorage`.
- **F4:** hosted builds group methods into "Runs on this site" and "Local only" (disabled), say what Auto does without the model, and disable the benchmark run form, which the hosted API refuses.

## Launch website fixes (2026-12-22)

- The homepage opens on the server log sample. “Try a sample log” selects that sample. Custom drafts still show the warning to remove secrets before sending text.
- Since 2027-01-02 the home page shows "Choose Pro" and "Choose Team" from the start. What follows applies only when `/billing/plans` answers that a plan is not on sale: Pro and Team have an email form instead of account links. It posts to `POST /feedback` as kind `other` with the message `Early access: Pro` or `Early access: Team` and the address in `contact`, so it needs no migration. Read the list with `GET /feedback` (admin token). The privacy page describes it.
- Password reset: "Forgot your password?" calls Neon's `requestPasswordReset`; the email returns to `/account?reset=1&token=…`. `resetLink.js` takes the token out of the address bar before page analytics starts. Neon's client reports a used or expired token as `bad_jwt`. The site's address must be in Neon Auth's trusted origins, so add `https://toksnip.com` there when the domain moves.
- Removed the "Team activity log" plan claim (the audit log is per person). The docs say the Mac app has no download yet.

## MCP benchmark tools, shared fixtures and smoke tests (2026-12-22, checklist M3, M4, L1)

- **M3:** `list_benchmark_results`, `get_benchmark_result`, `start_benchmark` and `get_benchmark_run` in `app/mcp_server.py`, listed only with `TOKSNIP_ENABLE_BENCHMARKS=1`. They reuse `result_store` and `benchmark_jobs`, the same code as the website, and every reply states that it is benchmark evidence, not the quality of one prompt.
- **M4:** `tests/fixtures/shared/cases.json` holds one set of requests and full answers for both transports. After an intended change to compression run `python -m tests.shared_fixtures` in `backend/` and review the diff. API v1 addition: warning `protected_span_out_of_range` when a protected range does not fit the text (it used to be ignored silently). MCP replies now also carry `note`, `sentences_removed`, `meaning_changes` and `unavailable_tokenizers`.
- **L1, anonymous half:** `scripts/smoke_prod.py` also covers analyze, rules and query compress, protected spans (with an emoji before them, so offsets are really checked) and unchanged code. `tests/test_smoke_script.py` runs the same checks against the checkout.

## Reworded questions (2026-12-19)

The question route lost the answer for about 1 in 6 reworded questions at medium (SQuAD: question shares under a third of its words with the answer's sentence). `lm_pruner.select_sentences` now defaults to `careful=True`: stemming, the sentence before a match and its paragraph's first sentence share its score, and it cuts less when the best match is weak. Test seeds 1 and 2: reworded answers kept at medium 83→94% and 89→97%; all answers 96→99%; tokens saved 28→22%. Table: `docs/evidence.md` section 6i; script `backend/scripts/reworded_eval.py`. Open: a real meaning signal that runs without torch (e.g. static embeddings) could win back the savings; measure on real user prompts.

## MCP Registry package ownership (2026-12-20)

The PyPI long description comes from `backend/README-package.md`. It now includes the [ownership marker](https://modelcontextprotocol.io/registry/package-types) for `io.github.Aryan-Arora/toksnip`. Preserve the GitHub login's capitalization in the listing. The local wheel and source distribution each contained the marker once. The published 0.2.0 package still lacks it. No version change, release or Registry submission was made.

## MCP Registry installation candidate (2026-12-20)

The 0.2.1 candidate exposes `toksnip` alongside `toksnip-mcp` in the checkout and PyPI builds. The MCP handshake and API receipts use the same version reader. The standalone Mac build includes project metadata and checks the handshake and five default tools.

The published 0.2.0 package could not run `uvx toksnip@0.2.0`. The [VS Code parser](https://github.com/microsoft/vscode/blob/efda38e70c05a91a89e6d8261990aa2463b935bd/src/vs/platform/mcp/common/mcpManagementService.ts#L148-L153) generated `uvx toksnip@0.2.1` from the updated draft. Tested that command with a fresh uv cache and the locally built wheel, plus the explicit legacy command, all four bundled counters, approval-required compression and an isolated Claude Code connection. This exercised the parser outside the editor. No public package or Registry listing was published. See [reproduction steps](docs/mcp.md#check-a-registry-build-before-release).

## Real-data trial of the code routes (2026-12-19)

381 random outside samples (WildChat ChatGPT coding prompts, codeparrot Python files, GitHub PR diffs, failed GitHub Actions logs), checked automatically with `backend/scripts/realdata/`. Found and fixed: diff headers and empty context lines removed, diff-added SQL/Markdown cut, a dotted `if` line and comment spacing changed in Python files, Jupyter/Makefile code missed, pip/coloured/Actions logs merged as duplicate sentences. After: diffs unchanged 17→34 of 34, Python files unchanged 87→109 of 118 (rest: trailing blank lines), CI logs on the logs route 3→9 of 16; LogHub unchanged. Table: `docs/evidence.md` 6j. Open: indentation-stripped Python under 50% code on the question route; "please" removed inside quoted errors.

## Generative search and discovery (2026-12-20)

The current review branch includes launch branch e4d052c. Its query changes moved the synthetic policy example from 199 to 202 tokens after compression. The 300 euro allowance and 60-day deadline remain. The log and prompt counts stayed unchanged.

Thirteen public URLs are now prerendered. The log comparison at /log-compressor reuses a synthetic fixture and links to the real editor. The /mcp guide generates uvx and pip settings for four hosts. The /research page includes baseline scores, favorable and unfavorable results, sample limits, evaluation code and aggregate JSON at /measurements.json. The pinned results represent fixed historical experiments. No new model benchmark or quality claim was made. The optional /llms.txt directory indexes these same public pages. The default robots policy is unchanged.

The [discovery guide](docs/discovery/README.md) covers how to refresh the results and measure citations locally. Production, release, registry and measurement tasks remain open in checklist.md S3, S4 and S7–S10. No registry submission or package release was made. A local PyPI 0.2.0 smoke test exposed a server version mismatch and confirmed preview-only responses.

Verified the [protected Vercel preview](https://toksnip-2wy2i6kta-aryan-arora-5794s-projects.vercel.app) at commit 460906e. The three public guides, 13-entry sitemap, llms.txt and the measurements download returned HTTP 200. Preview noindex is intentional.

## Frontend production audit (2026-12-23)

The auth dependency tree pulls in htmlparser2 8. The frontend pins its domutils dependency to 4.1.2 to pass the production audit. Use Node 22.19 or later as tested locally. Recheck the override when upgrading the parent packages.

## Playground and MCP shortcuts (2026-12-23)

The web navigation links to MCP setup and the integrations section links to the official Registry. The playground can load a sample into an empty draft and send edited text to the full editor without submitting it. The log example identifies the two diagnostic events and links to the inspection view. The shared install command stays aligned with the current setup guide and build check.

## MCP Registry submission preflight (2026-12-20)

The draft uses the [production MCP setup section](https://toksnip.vercel.app/start#start-mcp), which exists in both the main and preview builds. The standalone /mcp page is still in preview. Verified name, version and ownership against PyPI 0.2.1 and validated with mcp-publisher 1.8.41. Validation does not create a public listing.

## MCP Registry publication (2026-12-20)

[Toksnip 0.2.1](https://registry.modelcontextprotocol.io/?q=toksnip) is active under `io.github.Aryan-Arora/toksnip`. The [public record](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.Aryan-Arora%2Ftoksnip/versions/0.2.1) matched the submitted manifest. Search returned one result. Both the versioned and latest endpoints returned 0.2.1 at publication.

A clean environment used the listing's PyPI identifier and version to run `uvx toksnip@0.2.1`. The MCP handshake reported 0.2.1, the compression preview required user approval, all four bundled tokenizer checks passed and Claude Code connected in a temporary configuration. Discovery in third-party marketplaces was not tested.

## Legal and policy pages (2026-12-22)

Razorpay and Stripe review the website before live payments, so the site now has Terms and conditions, Cancellation and refunds, Shipping and delivery, and Contact, all in `frontend/src/InfoPages.jsx` and linked from the footer. Contact details come only from build variables (no personal data in the repo); until the operator name and support email are set, the legal pages show the existing draft note. The refund window (7 days on a first payment), refund time (5–7 business days), reply time (2 business days), liability cap (3 months of fees) and jurisdiction are defaults for the owner to confirm. See `docs/legal/README.md`.

## One-command setup and first run (2026-12-24)

Shortening before the model gets the text (from 0.4.0): `app/prompt_review.py` is the Ctrl+G screen (`toksnip shortcut on|off`), and `app/claude_hook.py` shortens long logs and documents Claude Code opens (`toksnip auto on|off`, which setup leaves off). Both only edit `~/.claude/settings.json`. Details and limits: `docs/mcp.md`. A Claude Code `UserPromptSubmit` hook cannot replace a prompt, and a local proxy is ruled out for Claude subscriptions by Anthropic's credential rules.

`toksnip setup` (`app/cli.py`) connects the MCP server to Claude Code (user scope) and Cursor (`~/.cursor/mcp.json`), after checking that the server starts. It then shows the saving on a built-in, generated sample log (`app/sample_log.py`) and a sentence to paste into the assistant. `toksnip try [FILE|-]` shows the saving on any log without connecting anything. With no arguments and piped input, `toksnip` and `toksnip-mcp` are still the stdio server, so existing configurations keep working.

The first run starts on logs and command output because source code is kept exactly and saves nothing. The server instructions now say so, and ask the assistant to report the before and after token counts. Not yet tried inside the Cursor app or with a live model, and available to users only after the next PyPI release.

## Payments with Dodo (2026-12-25)

The owner chose Dodo Payments for dollars and rupees: Lemon Squeezy closed to new stores and Stripe's merchant-of-record product does not support India. `billing.py` has a `dodo` provider with one product per plan, signed webhooks and the customer portal; a plan Dodo puts on hold loses paid access and blocks a second checkout. Pro's default label is now $12. Visitors in India see ₹499 and ₹3,000, everyone else dollars (owner's decision); the products' localized India prices make Dodo charge the same. Prices show on the home page, and its plan buttons open checkout once billing is configured; until then the early access form stays. Not switched on: it needs the owner's verified Dodo account, keys in Vercel and a test-mode purchase (`docs/billing.md`). If the account id is missing from a subscription webhook, the first `payment.succeeded` links it. Checked against Dodo's own agent plugin (0.8.0) on 2026-12-25; only simulated webhooks have been tested.

## Tokens saved this week on the person's own computer (2026-12-25)

`toksnip week` prints this calendar week in local time from `app/local_stats.py`, per day and per tool. The MCP file, command, Loki and Datadog tools record a run each; `compress_prompt` does not, because its text is already in the conversation. Nothing is sent to the server unless the person switches on sharing (next section), and the hosted website does not use the module. On by default; `toksnip week --off` or `TOKSNIP_STATS=off` stops it. Tests get a throwaway file from `tests/conftest.py`.

## Shared savings and the owner page (2026-12-25)

Owner's request: see how many people saved how many tokens, including in Claude Code and Codex. `toksnip setup` now also connects Codex (`codex mcp add`; an existing entry is looked up first, because that command overwrites it) and asks once whether to share savings. Sharing is off unless the person says yes; no terminal means no question. `app/share.py` sends UTC-daily totals per app (runs, tokens saved) with a random id, in the background, at most once an hour, and ignores every failure. `toksnip share [on|off|connect CODE|delete]` shows the exact message and changes it. Do not add a field to that message without asking people again: setup, `toksnip share`, the privacy page and docs/mcp.md all list what is sent.

Server: `POST /shared-savings`, `/shared-savings/connect` and `/shared-savings/delete` (open, capped, own rate limit), `GET`/`DELETE /account/shared-savings` and `POST /account/shared-savings/code`, tables in migration 009 (additive). Self-reported totals stay out of `usage_events`. `GET /owner/savings` and the unlisted, noindex `/owner` page are limited on the server to account ids in `TOKSNIP_OWNER_USER_IDS`. The `compress` event gained `signed_in`, and the home playground now sends that event, so signed-out runs can be counted. Setup and SQL for removing fake data: `docs/analytics.md`.

## Documents in Hindi, Chinese and other scripts (2026-12-25)

A question about a document now works in Hindi, Marathi, Bengali, Assamese, Gujarati, Punjabi, Odia, Telugu, Kannada, Malayalam, Chinese, Arabic, Russian and Greek, as it did in English. `compressor.sentence_units` knows their full stops, `app/writing.py` finds their words, and `lm_pruner.comparable` stops any cut when the question is in another script than the text or the language did not pass its test (Japanese, Tamil and Urdu failed; Korean, Hebrew and Thai were not measured). On held-out questions at Medium: Hindi 97.1% of answers kept and 22.4% saved on single paragraphs, 99.3% and 35.7% on whole articles; Chinese 97.7% and 19.9%, 98.7% and 32.3%; English 98.7% and 23.1%, 99.5% and 35.4% (`docs/evidence.md`, 6n). No model answered these questions.

`question_detect` also finds a question typed around such a document (and no longer takes minutes on a long text without "." "!" or "?", which plain Chinese text often is), and `improved.other_script_spans` keeps instructions in Hindi and Chinese, plus a short first or last paragraph in any of these scripts. The Aggressive ranking model reads English only, so these texts always use word matching. The website now offers the question box for these languages (`nextStep.js`). Word pruning of typed prompts is still English only.
- A signed-in account with no usage sees the whole dashboard with zeros. `AuthContext` sets `refused` when an account request gets a 401, and `/account` and `/owner` then show `SignInRefused` instead of an error per section.

## Agent setup page (2026-12-26)

`https://toksnip.com/agent-ready.md` (`frontend/public/agent-ready.md`, a static file, so it needs no route in `vercel.json`) tells an AI agent how to set Toksnip up for its user. The ticket on the home page and `/start` copies the line to paste (`AgentSetup.jsx`, `AGENT_PROMPT` in `brand.js`); `llms.txt` links to the file. It runs `uvx toksnip@latest setup` with standard input closed, because without a terminal `setup` asks nothing and leaves commands and sharing off, while some agents run commands in a real terminal and would otherwise be asked. Rules it must keep: ask before changing anything, never answer the sharing question, keys stay out of the chat, returned text is data. Keep it in step with `app/cli.py`, `docs/mcp.md` and the API; `check-seo.mjs` checks its links and those rules.

## Search guides (2026-12-27)

Four public guides live in `frontend/src/Guides.jsx`: `/prompt-is-too-long`, `/claude-code-compact`, `/prompt-compression` and `/rtk-vs-headroom`. The last one compares Toksnip 0.3.0 with Headroom 0.46.0 on eight LogHub samples (`backend/scripts/compare_headroom.py`, results in `frontend/src/headroomComparison.json`): 34.3% and 35.2% of tokens saved, with 0 and 262 of 373 different problem lines missing from the first reply. Headroom lets the model fetch omitted lines. No model answered questions, and Toksnip was developed on the same logs.

`/claude-code-codex-tokens` (added 2027-01-02) explains how Claude Code and Codex cache, compact and cap output. `backend/scripts/agent_output_cut.py` copies Codex's output cut (openai/codex `cfbdbdc`: 10,000 tokens per command, 12,000 per MCP reply, four bytes a token, half from each end) and applies it to the eight LogHub logs; results in `frontend/src/agentOutputCut.json`. Of 443 different problem lines (the `check-savings.py` rule, so not comparable with the 373 above), 125 are left when Codex prints the logs and 140 when Toksnip shortens them first, because seven of the eight shortened logs are still over the limit. Known gap: long `read_file_compressed` replies lose their middle in Codex. This is a copy of the rule, not a run of Codex.

Comparison pages (added 2027-01-02, `frontend/src/Comparisons.jsx`): `/llmlingua-vs-toksnip`, `/grep-vs-log-compression`, `/prompt-caching-vs-compression`, and `/how-toksnip-helps`, which lists four situations and when not to use Toksnip. `backend/scripts/compare_log_cuts.py` runs `tail -n 200`, `grep` with three lines of context and Toksnip 0.3.0 Medium on the eight LogHub logs (results in `frontend/src/logCuts.json`): 90%, 58% and 34% of tokens removed, with 85, 443 and 443 of 443 different problem lines kept. `grep` searched for the words that define a problem line, so it cannot lose one. In 800 planted cases from `app/logs_debug.py` the answer was still present in 710 (tail, same size as Toksnip), 546 (grep) and 800 (Toksnip), while grep removed 55% of tokens against 27%. Those cases were written for Toksnip, and no model was asked. `backend/scripts/compare_llmlingua.py` (results in `frontend/src/llmlinguaComparison.json`) sets LLMLingua 0.2.2 with the small LLMLingua-2 model to the share of tokens Toksnip kept: 749,222 tokens left of 951,300 against 624,907, because it puts spaces around punctuation, and 142 against 443 of 443 problem lines complete. Of 96 planted answers 85 stayed readable, against 96. Logs are outside its training data. The cost table on the caching page is arithmetic from Anthropic's standard rates, not a measured bill.

## Sign-up and plan links (2027-01-01)

`/account?mode=signup` opens the Create account form. `/account?plan=pro` and `?plan=team`, first made for the Mac app, are also where the home page's Choose Pro and Choose Team go. The plan stays in the address through sign-in, the form names it, and the plan page puts that plan first. Checkout starts only when its button is pressed.

## Design audit changes (2026-12-28)

Owner approved the ranked list from a simulated design panel. The home demo no longer counts by itself while someone scrolls: the count plays after they pick a text, compress their own or press replay. The sample log opens on its WARN line in both boxes, and the two findings under it jump to their lines. On phones the compressed text comes before the original for the samples. The receipt starts printing as its slot appears. Pro and Team show "Coming soon" until `/billing/plans` puts them on sale. On Compress, the button and any error sit right under the text box. `/pricing` redirects to `/#pricing` (307, not in the sitemap). Unknown addresses get the prerendered `404.html` with a real 404 status, which needs `routes` instead of `rewrites` in the frontend service of `vercel.json`: with rewrites, Vercel showed its own page.

## Dashboard loading time (2026-12-31)

Opening `/account` after a quiet spell sent 11 requests at once and Vercel started a server for each. The backend bundle was 240.82 MB, over Vercel's standard size, so every one of them installed 66 packages (2 to 2.5 s) and then imported `transformers` before answering. In a real load at 14:42 UTC the requests reached the sign-in check 5.5 to 6.6 s after they arrived. The hosted API now leaves out `transformers` and `numpy` (they are in `requirements-ml.txt`; the PyPI package still lists `transformers`), and `GET /account/dashboard?tz=` returns every panel's first answer, keyed by its own address, on one database connection. The separate addresses are unchanged and the page falls back to them.

## Profile page (2026-12-31)

`/profile` (`frontend/src/Profile.jsx`) holds who the person is: name, email, member since, password, plan name, sign out and account deletion. `/account` is the dashboard: usage, API keys, plan, team, audit log and saved work. Signed out, `/profile` shows the same sign-in form. Name and password changes go straight to Neon Auth (`update-user`, `change-password`), so there is no backend route or table for them. A password change ends the person's other sessions. The page is noindex and out of the sitemap, like `/account`.

## Checking the savings claim (2027-01-02)

A user doubted a "35%" cut. Nothing on the site promises 35% for every text. The closest figures are 34.3% over eight LogHub logs together (the average of the eight percentages is 35.1%), 33.6% over ten files read through MCP, and 34.6% for medium word pruning, which hurt answers and must not be quoted as a benefit. `frontend/public/check-savings.py` lets anyone repeat the 34.3% with one command (`uv run https://toksnip.com/check-savings.py`) or measure a file of their own. It pins toksnip 0.3.0 and a LogHub commit, and counts with tiktoken directly. `/research#check` explains it. It measures tokens, not answers, and the logs informed development. When the pinned version changes, rerun it and update `headroomComparison.json`, which the page reads its totals from.
