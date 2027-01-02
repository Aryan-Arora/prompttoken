# Toksnip completion checklist

The single list of what remains to make Toksnip a finished product. Claude and GPT/Codex both work from it. Read `AGENTS.md` first (workflow, branches, ledger), then this file, then `context.md` and `handoff.md`.

Updated: 2026-12-22

## How to use this file

1. Pick an unchecked item in the highest open priority. Do not start an item whose **Needs** are open.
2. Claim it: add a row to Active work in `AGENTS.md` and push it before editing. One agent per item.
3. Work on the **Branch** named for the item. Backend and research items go on `feature/backend`; frontend items go on a `feature/frontend-<topic>` branch; never mix them.
4. An item is done only when its **Done when** line is true and you have run its **Verify** step. Tick the box in the same commit, add the commit hash after the item, and add a ledger entry in `AGENTS.md`.
5. If an item needs a decision or an account only the owner has, mark it `BLOCKED: owner` with the question, and move on to the next item.
6. If the work changes behavior, API contracts, evidence or deployment state, update `context.md` too.
7. Never merge or push to `main` without the owner's explicit approval.

Owner tags: **Claude**, **GPT**, **Either**, **Owner** (needs the human).

## Invariants every item must respect

- `protected.intact` equals `protected.total`; protected spans are copied byte for byte.
- Never dedupe sentences that differ in negations, numbers or names.
- Quality retained is benchmark-only; no screen, API field or doc claims it for a single prompt.
- Every benchmark claim shows baseline score, sample size, seed, answer model, metric and confidence interval; negative and inconclusive results stay visible.
- No dollar-savings claims without a published price and a recorded date.
- No secrets, tokens, `.env` contents, personal data or prompt text in Git, logs or docs.
- The MCP server stays preview-only: no paste, replace, forward or send tool.

---

## P0-A. Evidence: can we back up the core claim?

- [x] **E1 Same-sample benchmark of the new methods** (Claude, `feature/backend`) Done 2026-12-04, commit `5b0515b`.
  Done when: `question_lm_safe_*` and `hybrid_*` have results next to all existing methods on SQuAD (n=200, seed 0, two answering models) and BoolQ (n=200, seed 0), committed in `backend/results/` with a ledger entry. GSM8K is not applicable: it has no question separate from the problem text, so these methods are not registered for it.
  Result: neither new method beats question-aware sentence selection or `lm_safe`; see `context.md`.
  Verify: `cd backend && python -m app.benchmark --task squad --n 200 --seed 0` (also `--model deepset/roberta-base-squad2`, and `--task boolq`); tables in `context.md` match the result files.

- [x] **E1b Test why question-conditioned scoring hurts** (Either, `feature/backend`) Run 2026-12-06: INCONCLUSIVE by the pre-registered rule, mechanism mostly supported; commit `a221209`.
  Needs: E1.
  Done when: the hypothesis that question-copied words look predictable and get pruned is tested (for example, count how many question-overlap words each method removes, and rerun with those words locked), and the outcome is recorded in `context.md` as confirmed, rejected or inconclusive.
  Verify: a small script or test is committed, with its output recorded in the ledger.

- [x] **E2 Usable HotpotQA baseline and rerun** (Either, `feature/backend`) Done 2026-12-04, commit `9bb290e`.
  Needs: E1 not required, but share the answer model decision with the owner.
  Done when: a generative answerer (Qwen2.5-1.5B-Instruct is already in the model allowlist) scores a usable uncompressed baseline on at least 100 HotpotQA examples, and only then is compression run on top; if the baseline stays unusable, the result is recorded as inconclusive and the old file is marked superseded in `context.md`.
  Verify: baseline score and exact match are stated in `context.md`; retained percentages come with confidence intervals; no retained value above 100% is presented as an improvement without a baseline that supports it.

- [x] **E3 More samples and more seeds** (Either, `feature/backend`) Done 2026-12-07 (SQuAD, BoolQ, GSM8K at n=500, seeds 0 to 2); commit `b766ab0`.
  Needs: E1, E2.
  Done when: the headline comparisons (SQuAD, BoolQ, GSM8K) are rerun at n of at least 500 or the full available validation set, with at least 3 seeds, and the report states the range across seeds.
  Verify: result files named by task, n, seed and model exist for each seed; `context.md` states which earlier conclusions held, weakened or reversed.

- [x] **E4 Stronger solver on GSM8K** (Either, `feature/backend`) Done 2026-12-07 at a reduced size (n=150, 2 seeds; see `context.md`); commit `32f0df9`.
  Done when: the GSM8K comparison is repeated with Qwen2.5-1.5B-Instruct (or stronger), and the noise floor is measured by rerunning the rule-based method and a whitespace-only perturbation across seeds.
  Verify: `context.md` states whether compression damage shrinks with a stronger model and what difference size counts as noise.

- [x] **E5 Task router** (Either, `feature/backend`) Done 2026-12-07: `auto` method in the service layer, API and MCP (uses router2 and rule auto-protect); benchmarks in `context.md`; commit `606012e`.
  Needs: E3 or E4 for the evidence behind its rules.
  Done when: a documented rule decides when to avoid word-level pruning (math and number-heavy prompts fall back to rules-only or sentence-level selection), it is exposed through the service layer for the API and MCP, and tests cover both routes.
  Verify: `cd backend && .venv/bin/python -m pytest` passes with new tests; a benchmark run shows the router does at least as well as the best single method on GSM8K and SQuAD.

- [x] **E6 Write-up** (Claude, `feature/backend`) Done 2026-12-07 (`docs/evidence.md`); commit `184fb95`.
  Needs: E1 to E4.
  Done when: `docs/evidence.md` describes datasets, methods, metrics, baselines, seeds, confidence intervals, where compression helps, where it hurts, security findings (guardrail survival and injection persistence), and limitations, with every number traceable to a result file.
  Verify: every figure in the write-up matches a file in `backend/results/`; a reviewer agent spot-checks five numbers.

- [x] **E7 Behavioral injection test** (Either, `feature/backend`) Run 2026-12-04, result INCONCLUSIVE (reference obedience 8.0% < 10%); rerun needs a model or template that obeys injections more often. Commit `0b42a53`.
  Done when: a generative model is given compressed prompts containing an injected instruction and the rate at which it obeys is measured for each method, with protected and unprotected conditions.
  Verify: result file and ledger entry exist; `context.md` separates text-survival findings from obedience findings.

- [x] **E8 Human-rating quality check (HelpSteer)** (Claude, `feature/backend`) Run 2026-12-07; judge agreement with humans only 0.31, so weak supporting evidence; commit `184fb95`.
  Needs: E3 and E4 finished (GPU), E6 not required.
  Done when: (a) a 300-example seed-0 slice of `nvidia/HelpSteer` (CC-BY-4.0, 0 to 4 human ratings) is stored under `backend/data/` (git-ignored; regenerate from the seed); (b) an AI judge is calibrated against the human helpfulness ratings on uncompressed responses and its agreement (rank correlation) is reported; (c) for about 100 prompts, each of rules, `lm_safe`, `lm`, `random_drop` (medium and aggressive) and the router is compressed, the answerer regenerates a response, and the calibrated judge scores it; (d) the report gives judge score retained with 95% intervals next to tokens saved, and states that no human rated the compressed outputs.
  Verify: result file and ledger entry exist; `context.md` says the judge agreement figure and that this is not real user review (that is T7); if judge agreement with humans is weak, the result is marked inconclusive.

## P0-B. Backend hardening

- [x] **B1 Rate and size limits** (Either, `feature/backend`) Done 2026-12-04, commit `95d9f99`.
  Done when: analyze, compress, lint, account and benchmark-result endpoints reject oversized bodies and excessive request rates with clear status codes, and limits are configurable by environment variable.
  Verify: tests send an oversized body and a burst of requests and get 413 and 429; the limits are documented in `context.md`.

- [x] **B2 Logging and health endpoints** (Either, `feature/backend`) Done 2026-12-04, commit `a55c76d`.
  Done when: structured error logs exist, `/health` and `/ready` endpoints exist, and neither logs prompt bodies, auth tokens or saved-run content.
  Verify: a test posts a prompt containing a marker string and asserts the marker never appears in captured logs.

- [ ] **B3 CI** (Either, `feature/backend`)
  Status 2026-12-22: the workflow is on `main` and its test, build, audit and secret-scan jobs pass there. One owner step is left (below). On 2026-12-22 GitHub never gave the `MCP install on macos-latest` job a machine and cancelled it after 20 minutes, which marked those runs (and open PRs) as failed; no step of ours ran. It passed on every `main` run before that, so re-run it. Since 2027-01-02 pull requests are checked once instead of twice, and the required frontend job includes the browser tests (`docs/ci.md`). BLOCKED: owner must confirm in Vercel that production deploys wait for the checks (Production Deployment Check).
  Done when: a GitHub Actions workflow runs the backend tests and the frontend build on every push and pull request, plus a dependency and secret scan, and the production deploy is gated on it.
  Verify: the workflow runs green on a pushed branch; a deliberately failing test turns it red in a throwaway branch.

- [x] **B4 Split `main.py`** (Claude, `feature/backend`) Done 2026-12-04, commit `d294bdc`.
  Needs: ask the owner before starting; this is a major refactor.
  Done when: routes, benchmark job orchestration and result persistence live in separate modules, the public API responses are unchanged, and all tests pass.
  Verify: tests pass unchanged; a before-and-after diff of the OpenAPI schema shows no breaking change.

- [x] **B5 Database integration tests** (Either, `feature/backend`) Done 2026-12-04, commit `ad4c820`.
  Done when: the real `prompt_runs` migration and the saved-run create, list and delete paths run in tests against a disposable Postgres.
  Verify: the tests run in CI against a service container and pass.

- [x] **B6 Pagination, CORS and API versioning** (Either, `feature/backend`) Done 2026-12-04, commits `f684bfe`, `7bacd5b`.
  Done when: saved-run listing is paginated and metadata-only, CORS lists exactly the production and local origins, and the public API carries a version that is documented as frozen.
  Verify: tests cover paging; `context.md` records the allowed origins and the version policy.

- [x] **B7 Durable benchmark jobs** (Either, `feature/backend`) Deferred for beta 2026-12-04: hosted benchmark execution is intentionally local-only.
  Needs: Owner decides whether hosted benchmark runs are a product requirement; skip if not.
  Done when: benchmark job state survives restarts and supports more than one run at a time, or the doc states that hosted runs are intentionally local-only.
  Verify: `test_hosted_benchmark_runs_are_disabled` confirms hosted execution returns 503; recorded benchmark results remain readable.

## P0-C. Accounts and privacy

- [ ] **A1 Full production account flow** (Either, `feature/backend`)
  Needs: Owner provides access to the production environment.
  Done when: one real signup, analyze, save, reopen and delete flow passes against production and the steps and date are recorded.
  Verify: the recorded steps are in `docs/launch-checklist.md`; no account data or tokens are written into the repo.

- [ ] **A2 Email verification** (Either, `feature/backend`)
  Needs: Owner picks the verification policy.
  Done when: public signup requires verification, or `docs/legal` states the chosen policy.
  Verify: a new signup cannot save runs until verified, if verification is required.

- [x] **A3 Account deletion** (Codex, `feature/backend`) Done 2026-12-04, commit `26e3816`.
  Needs: Owner decides immediate versus delayed deletion.
  Done when: a signed-in user can delete their account, which removes all saved prompt data and the sign-in identity, and the documented retention matches what the code does.
  Verify: a test creates runs, deletes the account and finds no rows; the privacy text matches.

- [ ] **A4 Retention, backups and legal contacts** (Owner, then Claude for text)
  Done when: the owner supplies a privacy and support email, retention and backup decisions are written into the privacy notice, and `docs/legal/launch-review.md` is complete.
  Verify: no placeholder text remains in `docs/legal`.

- [x] **A5 Origin and CSRF review** (Codex, `feature/backend`) Done 2026-12-04, commit `26e3816`.
  Done when: account endpoints are reviewed for CSRF and origin handling against the final domain, and findings are fixed or documented.
  Verify: a short review note in `docs/` lists what was checked and the result.

## P1-A. MCP and desktop

- [ ] **M1 Standalone macOS runtime smoke test** (Owner for the machine, Either for fixes, branch `feature/mcp-runtime`)
  Done when: the runtime built by `mcp-runtime/build-macos.sh` installs and runs from a host on a clean Apple Silicon Mac without Python or a repository checkout.
  Verify: the steps and macOS version are recorded in `mcp-runtime/README.md`.

- [ ] **M2 Signing and notarization** (Owner, branch `feature/mcp-runtime`)
  Needs: Owner has an Apple Developer ID.
  Done when: the Mac builds are signed and notarized and open without Gatekeeper warnings, with licence notices and checksums shipped.
  Verify: `spctl --assess` accepts the build; checksums are published beside the download.

- [x] **M3 Benchmark tools in MCP** (Either, `feature/backend`) Done 2026-12-22 on `feature/mcp-benchmarks-smoke`, commit `d21f8ed`.
  The four tools are listed only with `TOKSNIP_ENABLE_BENCHMARKS=1`: their descriptions cost about 590 tokens in every conversation, and the PyPI package has no recorded results or benchmark dependencies.
  Needs: B4 or an extracted benchmark service.
  Done when: `list_benchmark_results`, `get_benchmark_result`, `start_benchmark` and `get_benchmark_run` exist per `docs/product-direction.md`, each declaring that results are benchmark evidence and never per-prompt quality.
  Verify: MCP tests cover each tool, and protected-span and preview-only tests still pass.

- [x] **M4 Shared fixtures for API and MCP** (Either, `feature/backend`) Done 2026-12-22 on `feature/mcp-benchmarks-smoke`, commit `d21f8ed`.
  `tests/fixtures/shared/cases.json` drives `test_shared_http.py` and `test_shared_mcp.py`. It found two differences: MCP dropped the "already lean" note and three other fields (fixed), and the API silently accepted protected ranges that do not fit the text (now a warning; MCP refuses them).
  Done when: FastAPI and MCP responses are tested against the same fixtures so they cannot drift.
  Verify: one fixture set drives both test suites and both pass.

- [ ] **M5 Other platforms and host docs** (Owner decides, then Either)
  Done when: the owner decides on Windows and Linux support, and `docs/mcp.md` has setup steps for each supported host.
  Verify: a clean-machine walkthrough for each documented host succeeds.

- [x] **M6 Prepare the MCP Registry ownership marker** (Codex, `feature/backend`)
  The PyPI description in both local builds includes `io.github.Aryan-Arora/toksnip` with the exact GitHub login. Before submission, release a new package with owner approval and verify the marker on PyPI. Registry verification is still pending.

- [x] **M7 Match the MCP version and verify Registry installation locally** (Codex, `feature/backend`)
  Both [installation commands](docs/mcp.md#check-a-registry-build-before-release) report 0.2.1. Tested the VS Code parser output against the local wheel and verified Claude Code connectivity.
- [x] **M8 Verify public installation after the approved release** (Owner and Codex) Done 2026-12-20.
  Toksnip 0.2.1 is on PyPI and in the MCP Registry; a fresh public install, all four bundled counters and a Claude Code connection were checked (ledger, `9c10afd` and `e980342`).
  Scope: check the public PyPI description, repeat M7 without local packages, authenticate the publisher, publish the approved listing and verify discovery and installation from a fresh client.

## P1-B. Frontend and product

All frontend items use `feature/frontend-<topic>` branches, not `feature/backend`.

- [x] **F1 First-run guidance** (Either) Done 2026-12-22 on `feature/frontend-usage-limits`.
  Done when: a first-time user sees a short explanation of protected spans and the risk check inside Analyze and Compress.
  Verify: a browser walkthrough with a cleared cache shows it once and it can be dismissed.

- [x] **F2 No single-prompt quality claims** (Either) Done 2026-12-22 on `feature/frontend-usage-limits`. Every use was benchmark-scoped already; the home page figures and the risk check now link to their evidence.
  Done when: every screen, tooltip and marketing page is checked and none implies measured quality for a single prompt; benchmark claims link to evidence.
  Verify: a text search for "quality" and "retained" across `frontend/src` and `docs/marketing` finds only benchmark-scoped uses.

- [x] **F3 Benchmark tab verification** (Either) Done 2026-12-22 on `feature/frontend-usage-limits`. No fault found. HotpotQA is only marked inconclusive on the old weak-baseline run, because E2 is done. Screenshots: `docs/images/benchmarks-check-2026-12-22.jpg`.
  Done when: all five tasks (SQuAD, GSM8K, HotpotQA, BoolQ, security) load in a real browser, the chart scales above 110%, and HotpotQA is labelled inconclusive until E2 is done.
  Verify: screenshots at desktop and phone width are attached to the ledger entry.

- [x] **F4 Hosted method labelling** (Either) Done 2026-12-22 on `feature/frontend-usage-limits`.
  Done when: the UI clearly shows which methods run in the hosted build and which are local-only, and the local-only ones are disabled with an explanation.
  Verify: the hosted selector never offers a method the hosted backend cannot run.

- [x] **F5 Motion design decision** (Owner) Done 2026-12-06 on `feature/frontend-professional-polish`.
  Done when: the owner decides whether to bring back scroll motion; if yes, a new branch builds it without the flashcard look and the owner approves a preview first.
  Decision: use one-time explanatory motion on the marketing page and user-triggered motion in the product workspaces. The hero stages in once, sections reveal once on entry, evidence bars draw once, and the decorative sculpture drifts slowly. The landing product theater changes mode only when the visitor selects Analyze, Compress, or Benchmark. The optional 3D workspace guide remains collapsed by default, reduced-motion is respected, and the rejected long scroll-chapter flythrough does not return.
  Verify: preview link reviewed by the owner before any merge.

- [x] **F6 Homepage walkthrough and workspace guides** (2026-12-23, `feature/frontend-professional-polish`)
  Switch between Analyze, Compress and Benchmarks with a keyboard. Check that the preview keeps its height, the saved SQuAD run matches the displayed seed, and the guides show one readable example at a time. Verified locally in Chrome with reduced motion and regular motion.

## P1-C. Launch

- [ ] **L1 Production smoke tests** (Either, `feature/backend`)
  Status 2026-12-22: the anonymous half is automated in `backend/scripts/smoke_prod.py`: analyze, rules, query and Auto compress, protected spans on every reply, and code left unchanged. It runs against production every six hours and after deploys, and against the checkout in every backend test run. Still open: sign-in, save, reopen and delete, which need a test account (A1, owner).
  Done when: automated tests cover anonymous analyze, rule and query compress, protected spans (`protected.intact` equals `protected.total`), sign-in, save, reopen and delete against production or a staging copy.
  Verify: the suite runs from CI and passes.

- [ ] **L2 Monitoring and alerts** (Either)
  Done when: uptime and error alerts cover the frontend, API and database, and alert text never contains prompt content.
  Verify: a forced error triggers an alert to the owner.

- [ ] **L3 Hosted model-method boundary** (Either, `feature/backend`)
  Needs: Owner decides whether hosted model inference is offered.
  Done when: the decision is implemented, with model methods either disabled or backed by durable inference, and documented.
  Verify: the hosted API refuses disabled methods with a clear error.

- [ ] **L4 Domain and trusted origins** (Owner, then Either)
  The backend trusts `https://toksnip.com` since 2026-12-22. Links, the sitemap and smoke tests moved to it in `feature/domain-public-address`, which must merge only after the owner has connected the domain in Vercel and GoDaddy and added it to Neon Auth. Do not redirect toksnip.vercel.app: SDK 0.2.0 calls it.
  Done when: the final domain is chosen and trusted origins, CORS, legal pages and smoke tests all use it.
  Verify: L1 passes on the final domain.

- [ ] **L5 Feedback and analytics** (Owner decides)
  Done when: a feedback path exists and privacy-safe events are added, or the launch explicitly ships without analytics and the privacy notice says so.
  Verify: the notice matches what the code sends.

- [ ] **L6 Release candidate review** (Either, then Owner)
  Needs: all P0 items done and P1 items done or consciously deferred.
  Done when: every item above is ticked or marked deferred with a reason, claims are frozen to verified evidence, and the owner signs off.
  Verify: this file has no unchecked P0 item.

## P1-D. Search visibility and generative engine optimization (GEO)

- [x] **S1 Technical SEO build** (Codex, `feature/premium-product-experience`, `c88d63c` and `c7e6ecd`)
  The web build now renders thirteen public pages with unique metadata, canonical URLs, JSON-LD and a social preview. The sitemap lists only public pages. The account shell and 404 use noindex. Vercel serves clean URLs and marks API responses noindex.
  Verify with `cd frontend && npm run build` and `node scripts/check-seo.mjs http://127.0.0.1:4173` while Vite preview is running. The Mac build stays client-only.

- [x] **S2 Make product facts and evidence citable** (Codex, `feature/premium-product-experience`, `c88d63c`)
  The documentation explains the product, the local MCP approval boundary and when to avoid compression. The benchmark page links to LogHub and IFEval results, including the limits of each test. Both are readable without JavaScript.
  Verify the links against the published result files. Confirm the browser still loads interactive runs after hydration.

- [ ] **S3 Production routing and indexing checks** (Either, after release approval)
  Preview passed at `c7e6ecd` on 2026-12-19. A protected preview always returns noindex headers, so production still needs a separate check.
  Run `cd frontend && node scripts/check-seo.mjs https://toksnip.com` against the approved deployment. Check that public HTML has no noindex headers, the API and account do, unknown URLs return 404 and /benchmark redirects to /benchmarks. Confirm the web compressor, API, sign-in and protected account routes still work. Review actual share previews, canonical URLs, JSON-LD and the legal pages. Keep preview deployments out of search.

- [ ] **S4 Final domain and search dashboards** (Owner, then Either)
  Coordinate with L4 when the domain is chosen. Update the public origin, robots sitemap location, security.txt, llms.txt, discovery scoring URL allowlist, API examples, links, registry listing and redirects. Verify ownership in Google Search Console and Bing Webmaster Tools. Submit the sitemap, inspect the homepage, tools, docs and benchmarks, and track indexing errors and field Core Web Vitals. Verify again after moving domains. The code side is done in `feature/domain-public-address`. The Registry listing still links to toksnip.vercel.app, which works, and changes with the next published version.

- [x] **S5 Product use cases and source data** (Codex, `feature/premium-product-experience`, `460906e`)
  Built /log-compressor, /mcp and /research. Added an optional llms.txt index, downloadable aggregate measurements, pinned source files and a negative result. Verify with `cd frontend && node scripts/measurements.mjs && npm run build`. See [the discovery guide](docs/discovery/README.md) for the search sample and query map.

- [x] **S6 Prepare discovery checks and directory listing** (Codex, `feature/premium-product-experience`, `460906e`)
  Verified PyPI 0.2.0 preview behavior, prepared a schema-checked Registry draft, reconciled setup instructions, and tested the local scorer with synthetic observations. The ten questions separate six unbranded queries from four branded queries.

- [ ] **S7 Verify AI search after the production release** (Either with owner access)
  Run S3 on production. Review real crawler logs and firewall decisions for Googlebot, Bingbot, OAI-SearchBot and Claude-SearchBot. Check /measurements.json, /llms.txt and the three new pages publicly. Verify the dataset in schema validators and inspect canonical URLs in Search Console. Training crawler policy remains a separate owner decision.

- [x] **S8 Publish the MCP listing** (Codex and Owner, 2026-12-20)
  [Toksnip 0.2.1](https://registry.modelcontextprotocol.io/?q=toksnip) is active. Verified search, the exact [manifest](docs/discovery/server.json), latest version, fresh PyPI install and Claude Code connection. See [future release checks](docs/discovery/README.md#mcp-registry-release-handoff).

- [ ] **S9 Measure visibility and outcomes** (Either after launch, coordinated with L5)
  Collect the first real AI answer baseline with [the question set](docs/discovery/questions.json) and repeat monthly using the local scorer. Separate citations, mentions, inaccuracies, Bing AI Performance, organic clicks and referral visits. Validate demand in search dashboards before adding pages for stack traces, JSON, tokenizer comparisons or API costs. Measure first compression and API onboarding only through privacy-approved aggregate data. Exclude customer prompts, keys, account identifiers and query strings.

- [ ] **S10 Independent verification** (Owner approval before outreach)
  Invite developers to reproduce the comparisons on non-sensitive examples. Confirm listings and links in documentation and package profiles. Track independent reviews, publish corrections and retain unfavorable results. Never invent reviews or citations.

## P1-E. Launch follow-ups (added 2026-12-19)

- [x] **C1 Never cut inside code** (Claude, `feature/backend`) Done 2026-12-19, PR 59 (`3ac2596`), extended on real data in PR 62. On `main`.
  Checked again 2026-12-22 on `main` f63ee63: `app/code.py` locks code on every Auto route and `tests/test_code_safety.py` and `tests/test_code_realdata.py` pass. Median code saving in the 1,000-customer simulation: 0% from C1 alone, 14.2% with the first part of C2.
  Found 2026-12-19: when a prompt has a question plus pasted code, Auto picks the question route and drops "sentences" of code by word overlap. On a 26 KB Python file with "Why does checkout crash when currency is inr?" it reported 44% saved, but the output no longer parses (syntax error), it deleted the body of `price_id` (the function with the bug), and it gave no warning. The JSX example lost 14 pieces the same way. Production (main 1385350) behaves the same.
  Done when: fenced code blocks and code-looking text are never sentence-cut or word-pruned. They are locked, and only the prose around them is compressed. Auto reports `route: "code"` with an honest saving (often under 5%) and the "already lean" note.
  Verify: tests with Python, JS/TS, JSX, a diff and JSON pasted under a question. Python output still parses with `ast.parse`, and every non-removed code line is byte-identical. Rerun the 1,000-customer simulation and record the code median.

- [ ] **C2 Code-aware compression** (Claude, `feature/backend`)
  Status 2026-12-22: stack frames, JSON and test output merged in PR 60. Diff context and Python function shortening built on `feature/code-savings-2`. How it fits C1: Light and Medium never drop code beyond library stack frames and unchanged diff context; only Aggressive shortens functions, only when the question or traceback names one, and it always lists them in a warning.
  Measured on real code (`backend/scripts/realdata/shrink_check.py`, o200k): 80 of 80 commits' diffs still apply and give the same files, median 28.4% saved; 80 of 80 standard-library files still parse with the asked-about function unchanged, median 40.2% saved at Aggressive. These measure size and correctness of the edit, not answer quality.
  Status 2026-12-25 (`feature/code-savings-js`): JavaScript and TypeScript functions are shortened too, under the same rules. Real npm sources: 316 of 316 pastes still compile with the asked-about function unchanged (`docs/evidence.md` 6m). The 30-prompt check met its pass mark, set in advance: gpt-oss-20b fixed 16 of 30 bugs from full Python files and 17 of 30 from shortened ones, with 27% fewer tokens (6l). A drop of up to about 20 points is not ruled out, so function shortening stays Aggressive only.
  Still open: the opt-in to drop docstrings and comments. Before moving function shortening to Medium: a larger check, with JavaScript and TypeScript and with more cases where the buggy function was cut.
  Needs: C1.
  Measured on real files (o200k tokens, 2026-12-19). Safe changes first:
  | Change | Saving | Risk |
  |---|---|---|
  | Stack traces: collapse library frames (`site-packages`, `node_modules`) to "... N library frames ...", keep the user's own frames and the error line | 81% of the trace | low |
  | JSON: minify whitespace | 25% | none for meaning |
  | Diffs: keep 1 line of context instead of 3 | 9% | low |
  | Python: drop docstrings and `#` comments (opt-in, off by default) | 14.5% | medium: the user may be asking about them |
  | Function slicing: keep functions named in the question or traceback plus what they call; others become `def name(args): ...` | 59% | medium: shown as a clear "N functions shortened" note, available at aggressive or when a traceback names functions |
  | Whitespace or indentation | 0–1.4% | not worth doing |
  Done when: the transforms above exist behind the code route. Python uses `ast` (structure-aware, never breaks syntax). JS/TS uses a parser such as tree-sitter, or stays at the safe transforms. Each change is listed in the diff with the reason.
  Verify: per-language tests (output parses; kept functions byte-identical). A small answer-quality check: 30 real "fix this bug" prompts answered with and without compression by one model, reporting how often the fix is still correct.

- [ ] **G1 Speak in usage limits, not dollars** (Either, `feature/frontend-<topic>`)
  Status 2026-12-22: built on `feature/frontend-usage-limits` (home, Get started, "about N% more room", guide page `/claude-code-limit`). On 2026-12-23 the owner replaced the old homepage headline with usage-limit wording that names no single AI product (`feature/frontend-home-headline`). This supersedes the same-day note to keep "Compress prompts. Cut token costs." The share image matches.
  Why: OpenSEO 2026-12-16. "claude usage limit" gets 5,400 searches a month in the US, and "claude code usage limit" 1,000 (US) and 1,900 (India). "reduce token usage" gets 70 and "llm cost optimization" 30. Chat users and students pay nothing for AI, so dollar savings mean nothing to them. Their pain is hitting the limit.
  Done when: the homepage leads with "Make your AI limits last longer." for any AI model and Get started explains how to make a Claude Code limit last longer. Results show "about N% more room in your limit" next to tokens saved. Dollar savings stay on the API, account and pricing pages, where payers look. A guide page "Make your Claude Code limit last longer" uses only measured numbers.
  Verify: no page claims a specific number of extra messages (limits are not published per token). The copy follows invariants and F2. The owner reviews the preview.

- [ ] **X1 Browser extension: Shrink inside ChatGPT, Claude and Gemini** (Claude, `feature/extension`, after launch)
  Why: in the simulation, 380 of 1,000 people (students, ChatGPT users, non-English users) mostly don't stay and none pay, because copying text between Toksnip and the chat site is too much effort. "chatgpt extension" gets 4,400 searches a month in India.
  Done when: a Manifest V3 extension for Chrome, Edge and Brave (Firefox later) adds a Shrink button next to the composer on chatgpt.com, claude.ai and gemini.google.com. It compresses only when clicked, shows before/after tokens and a diff, and the user chooses Replace or Undo. It never sends or submits the message. Rules cleanup runs inside the browser (no prompt leaves the machine). Bigger compression calls the Toksnip API only after the user turns it on. Site layouts are handled by one small adapter per site, with a plain "copy and paste" fallback when the composer cannot be found.
  Verify: tests on all three sites, plus a privacy section in the store listing that matches the code. The Chrome Web Store listing is submitted by the owner (developer account, one-time fee).

## P2-A. Custom compression model R&D (Claude, `feature/backend`, gated)

This is the process for deciding whether Toksnip should train or fine-tune its own model. It does not change the research-v1 non-goal: do not spend compute on training until the evidence and data gates below are satisfied. The first target should be a small compression scorer/ranker, not a model that rewrites or submits prompts autonomously.

- [ ] **T1 Go/no-go target and success contract** (Claude, then Owner approval)
  Needs: E1b, E3, E4 and E6.
  Done when: `docs/model-training-plan.md` states the specific failure that simpler rules, query-aware selection and the task router do not solve; names the prompt families in scope; and pre-registers the minimum improvement required at matched token savings. It must include protected-span integrity, downstream quality, latency, memory and model-size limits—not token reduction alone.
  Verify: every proposed target is linked to benchmark evidence, and the owner explicitly records “train”, “collect data first” or “stop”. A “stop” result is valid.

- [ ] **T2 Training-data contract, consent and licensing** (Claude)
  Needs: T1 approved.
  Done when: the dataset schema records original prompt, optional question, protected spans, candidate deletion/keep decisions, accepted and rejected compression, prompt family, compression level, downstream task result and provenance. The plan defines explicit opt-in for any product telemetry, PII/secrets removal, retention, deletion and licences. Real user prompts are private by default and never committed to this public repository.
  Verify: privacy/legal review matches the collection code before collection begins; a synthetic fixture proves export and deletion without containing personal prompt data.

- [ ] **T3 Leakage-safe dataset builder** (Claude)
  Needs: T2.
  Done when: a reproducible builder creates versioned train, validation and test manifests; groups examples by source and near-duplicate family before splitting; prevents the same benchmark passage or prompt template crossing splits; preserves names, numbers, negations and protected bytes; and records dataset hashes and licences.
  Verify: automated tests detect intentional duplicates and split leakage, and assert `protected.intact == protected.total` for every emitted example.

- [ ] **T4 Frozen evaluation suite and simple baselines** (Claude)
  Needs: T1; can run in parallel with T2–T3.
  Done when: the held-out suite covers passage QA, yes/no QA, multi-hop QA, math/number-heavy prompts, safety rules, prompt injection and developer/code prompts. It compares rules, query-aware selection, safe LM pruning, hybrid, router and random dropping at matched savings. Metrics include downstream score with 95% confidence intervals, protected integrity, negation/number/name preservation, meaning-risk rate, latency, memory and artifact size.
  Verify: the suite is frozen before training, baseline result files are committed, and the training process cannot read held-out labels or examples.

- [ ] **T5 Architecture and training pilot** (Claude)
  Needs: T3 and T4.
  Done when: the cheapest plausible scorer/ranker is selected through a documented pilot. Compare at least the existing question-conditioned scorer with one parameter-efficient fine-tune; prefer token or span keep scores over free-form rewriting. Record base-model licence, tokenizer, input format, protected-mask handling, seed, hyperparameters, dataset hash, compute time and checkpoint hash.
  Verify: the pilot is reproducible from a checked-in config and produces an ablation table; no checkpoint or dataset containing private prompts is committed to Git.

- [ ] **T6 Held-out, adversarial and multi-seed evaluation** (Claude)
  Needs: T5.
  Done when: the candidate is evaluated without tuning on the frozen suite across at least three seeds. Results report the uncompressed baseline, matched token savings, downstream metric, confidence intervals and negative/inconclusive outcomes. Adversarial cases explicitly cover protected rules, prompt injection, negations, names, numbers and relational math language.
  Verify: the model beats the best simple baseline by T1's pre-registered threshold without violating any invariant. Otherwise record “do not ship” and stop; do not move the goalposts after seeing results.

- [ ] **T7 Consent-first shadow evaluation** (Claude, then Owner)
  Needs: T6 passes and the production privacy flow is complete.
  Done when: an opt-in preview can show the trained candidate beside the existing method without automatically replacing, forwarding or submitting a prompt. Only explicit accept/reject feedback is stored under the T2 policy, and per-prompt “quality retained” is never claimed.
  Verify: production smoke tests prove preview-only behavior, opt-out and deletion; a report separates user preference from benchmark-measured quality.

- [ ] **T8 Versioned release, rollback and monitoring gate** (Claude)
  Needs: T7 and owner approval.
  Done when: the model card, licence, dataset version, evaluation report, artifact checksum, resource requirements and known failure modes are published; API/MCP responses identify the model version without breaking v1; rollout starts local-only or behind a flag; and instant rollback to the existing router is tested.
  Verify: CI reproduces a small deterministic evaluation, the full release report matches frozen result files, protected-span tests pass, and a rollback drill succeeds. Hosted inference remains disabled unless L3 is separately approved.

## After beta (do not start before L6)

- [ ] Add organization workspaces, quotas and billing only after usage patterns are known.
- [ ] Benchmark hosted latency, cold starts, database connections and concurrency under load.
- [ ] Add LongBench after the evaluation pipeline is stable.
- [ ] Add more tokenizers, including gated ones, once licence handling is settled.

## Owner decisions still open

1. Target answer model and sample sizes for E2 and E3.
2. Whether hosted benchmark runs and hosted model inference are product requirements (B7, L3).
3. Email verification policy, deletion timing and retention period (A2, A3, A4).
4. Privacy and support email (A4). Final domain: toksnip.com, bought 2026-12-19 (L4).
5. Windows and Linux support (M5).
6. Analytics or no analytics (L5).
7. (Decided 2026-12-06, F5.) Scroll motion: one-time motion only.
8. Whether T1's evidence supports training at all, and which consented/licensed data sources T2 may use.
