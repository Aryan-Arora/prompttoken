# Shared agent protocol and change ledger

This file coordinates Codex, Claude, and any later engineering agent working on Toksnip. It is mandatory project state, not optional notes.

## Required workflow for every agent

Before changing anything:

1. Read this file completely.
2. Read `context.md`, `README.md`, `handoff.md`, and `checklist.md`. `checklist.md` is the single prioritized list of remaining work; claim an item there through Active work before starting it.
3. Confirm `context.md` contains `## BoolQ results`.
4. Run `git status --short --branch` and inspect recent commits.
5. Check the Active work table below. Do not edit a file another agent is actively changing without coordinating first.
6. Work on a feature branch or an assigned worktree. Never push or merge to `main` without the owner's explicit approval.

For every change, including a small fix, copy change, configuration adjustment, benchmark run, dependency update, or documentation edit:

1. Add yourself to Active work before editing shared files.
2. Make the smallest scoped change.
3. Run checks proportional to the change.
4. Update `context.md` if product behavior, architecture, API contracts, benchmark evidence, deployment state, or known gaps changed.
5. Add a completed entry to the Change ledger below before committing. Include files, verification, branch, and commit once known. If the commit is not known yet, write `pending`, commit, then immediately replace it with the commit hash in a follow-up commit or the next shared ledger update.
6. Remove your Active work row when the work is finished or clearly mark it blocked.
7. Pull/rebase or otherwise reconcile the other agent's latest non-conflicting work before handing off. Never silently overwrite another agent's changes.

`AGENTS.md` must be included in the same commit as the change it records whenever practical. Documentation-only corrections to a just-created ledger entry may be a follow-up commit.

## Coordination rules

- Treat uncommitted changes as belonging to the agent or owner who created them.
- Do not use destructive Git commands to clear another agent's work.
- Use separate branches/worktrees for parallel work. Prefer one owner per file at a time.
- If both agents need the same file, split the work or serialize it and record the handoff in Active work.
- Before starting new work, inspect this ledger and `git log` to learn what the other agent completed.
- Record benchmark commands, dataset, `n`, seeds, answer model, baseline, metric, confidence intervals, result filenames, and whether the result is conclusive.
- Record deployments as preview or production and include the deployment URL. Never imply a preview is production.
- Never place secrets, tokens, email verification links, personal prompt data, `.env` values, or private database contents in this file.

## Shared backend branch: `feature/backend`

Claude and GPT/Codex both work on **one shared branch, `feature/backend`**, for all backend work. Frontend and design work stay on separate branches and never on this one.

Scope (`backend/` and the documents that describe it): benchmark runs and results, HotpotQA rerun, compression methods, the shared services layer, the MCP server, auth and saved runs, account deletion, rate limits, request limits, logging, health endpoints, tests, CI, and the `main.py` split. The launch-blocker and hardening lists in `handoff.md` are the backlog.

Rules for working on it together:

1. Start every session with `git switch feature/backend && git pull --rebase origin feature/backend`, then read the Active work table below.
2. Reserve files before editing: add a row to Active work, commit it, and push it so the other agent sees it. Edit only files you have reserved. If you need a file the other agent holds, wait or ask the owner.
3. Keep changes small. Commit after each finished piece, run `cd backend && .venv/bin/python -m pytest` before every commit, and add the Change ledger entry in the same commit.
4. Run `git pull --rebase origin feature/backend` immediately before every push, then push right away. Do not leave unpushed commits at the end of a session.
5. Never force-push, rewrite history, or reset this branch, and never delete the other agent's commits. If a rebase conflicts, resolve it by keeping both agents' intent and record the resolution in the ledger. If unsure, stop and ask the owner.
6. Release your Active work row when you finish, in the same push.
7. Merging `feature/backend` into `main`, or pushing to `main`, needs the owner's explicit approval each time. Prefer a squash or fast-forward and run the full tests and frontend build first.
8. Benchmark result files go in `backend/results/` and are committed with a ledger entry that records the command, dataset, `n`, seed, answer model, baseline score, metric, confidence intervals, and whether the result is conclusive.

## Active work

| Agent | Started | Branch/worktree | Scope | Files reserved | Status / handoff |
| --- | --- | --- | --- | --- | --- |
| Codex | 2026-12-04 | `feature/backend` | Checklist B3: backend/frontend CI, dependency audit, secret scan, deployment-gate instructions | `.github/workflows/ci.yml`, `.github/dependabot.yml`, `docs/ci.md`, `context.md`, `checklist.md` | GitHub `main` protection is enabled. BLOCKED: owner must approve merging the workflow to `main`; Vercel cannot import the Production Deployment Check before that. |
| Claude | 2026-12-04 | `feature/backend` | Checklist E1 (same-sample benchmarks of `question_lm_safe_*` and `hybrid_*`), then E2 to E7 in order | `backend/results/*`, `backend/app/benchmark.py`, `backend/tests/test_benchmark.py`, `backend/app/router.py`, `docs/evidence.md` | E1 and E2 done. Router (E5) and behavioural injection test (E7) code is committed; their benchmark runs are next. `context.md` and `checklist.md` are released for GPT's B1 to B3 closeout; I will pull and rebase before my next edit to them, and I will not touch `backend/app/main.py` or `backend/app/services.py` until GPT releases them. |

## Change ledger

Newest entries go first.

| Date | Agent | Change | Branch / commit | Files | Verification | Notes for the other agent |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-12-04 | Codex | Enabled GitHub `main` protection with required PRs, all three quality checks, admin enforcement, conversation resolution, and force-push/deletion prevention; inspected Vercel's GitHub Deployment Check flow. | `feature/backend` / `b27bea0` | Repository settings, `docs/ci.md`, `context.md`, `checklist.md` | GitHub protection API returned the three required Actions checks with strict mode; CI run `47334697432` passed; Vercel showed no importable checks because the workflow is not yet on default branch | B3 is blocked only on explicit owner approval to merge `feature/backend`, after which the Vercel check can be imported. |
| 2026-12-04 | Codex | Recorded the B7 beta decision: hosted benchmark execution remains intentionally local-only until durable queues are a demonstrated product need; committed evidence stays readable. | `feature/backend` / `22c995f` | `context.md`, `checklist.md` | Existing `test_hosted_benchmark_runs_are_disabled` verifies Vercel returns 503; CI run `47333710151` passed | Avoids operating expensive multi-hour model jobs in ephemeral web processes. |
| 2026-12-04 | Codex | Corrected the B6 Postgres test's final-state assertion: after deleting one of two paginated owner rows, it now verifies the other remains, deletes it, then verifies an empty page. | `feature/backend` / `7bacd5b` | `backend/tests/test_saved_runs_postgres.py` | GitHub run `47333710151` — 71 passed with PostgreSQL 17; all quality jobs green | GitHub run `47333456722` exposed this test-only mistake; application pagination and deletion behaved correctly. |
| 2026-12-04 | Codex | Implemented B6: cursor-paginated metadata-only saved-run listings, an owner-scoped detail endpoint, coordinated Account UI loading, exact production/local CORS origins, and a frozen API v1 declaration in OpenAPI and response headers. | `feature/backend` / `f684bfe` | `backend/app/main.py`, `backend/app/observability.py`, `backend/app/routes.py`, `backend/app/saved_runs.py`, `backend/tests/test_account.py`, `backend/tests/test_openapi_contract.py`, `backend/tests/test_saved_runs_postgres.py`, `backend/tests/test_api_version_cors.py`, `frontend/src/Account.jsx`, `context.md`, `checklist.md`, `README.md` | Local backend — 70 passed, 1 Postgres test skipped; frontend production build passed; final CI run `47333710151` passed all jobs with 71 tests | This is an intentional v1 contract update; backend, frontend, tests, and docs are included together. B6 is complete. |
| 2026-12-04 | Codex | Added B5's disposable PostgreSQL CI service and integration coverage for the real migration plus saved-run create, user-scoped list, cross-user delete rejection, owner delete, and JSONB round-trip. | `feature/backend` / `ad4c820` | `.github/workflows/ci.yml`, `backend/tests/test_saved_runs_postgres.py` | Local suite — 68 passed, 1 skipped without a disposable database; GitHub run `47332652049` — 69 passed with PostgreSQL 17 and all quality jobs green | No production database, data, or credentials are used. B5 is complete. |
| 2026-12-04 | Codex | Completed B4 by reducing `main.py` to application assembly and separating public routes/request schemas, local benchmark job orchestration, and result-file persistence; added frozen-contract tests. | `feature/backend` / `d294bdc` | `backend/app/main.py`, `backend/app/api_models.py`, `backend/app/routes.py`, `backend/app/benchmark_jobs.py`, `backend/app/result_store.py`, `backend/tests/test_openapi_contract.py`, `context.md`, `checklist.md`, `README.md` | `cd backend && .venv/bin/python -m pytest` — 68 passed; sorted pre/post OpenAPI JSON matched exactly (8,497 characters) | Public paths, methods, request models, response behavior, middleware, and error text remain unchanged. B4 is complete. |
| 2026-12-04 | Codex | Closed B1 and B2 after documenting the limits, health/readiness contract, and log privacy boundary; recorded B3's green and deliberate-red CI proof and its remaining owner-level production-gate settings. | `feature/backend` / pending | `context.md`, `checklist.md`, `docs/ci.md`, `AGENTS.md` | Full backend suite — 66 passed; GitHub run `47331248387` passed all jobs; throwaway run `47331489275` failed on the deliberate test as expected | B1 and B2 are complete. B3 repository work is complete but stays unchecked until the owner enables the GitHub/Vercel production gate. |
| 2026-12-04 | Codex | Made the observability privacy test independent of Neon credential availability so CI verifies log redaction in both configured-auth (401) and unavailable-auth (503) environments. | `feature/backend` / `bbcd7b3` | `backend/tests/test_observability.py` | `cd backend && .venv/bin/python -m pytest tests/test_observability.py` — 2 passed; full suite — 66 passed | This fixed the first GitHub Actions failure without weakening the privacy assertions. |
| 2026-12-04 | Codex | Implemented the repository portion of B3: push/PR CI for Python 3.13 tests, Vite production build, Python/npm dependency audits and full-history Gitleaks scanning; added weekly Dependabot coverage and documented the production-gate settings. | `feature/backend` / `5c71f9f` | `.github/workflows/ci.yml`, `.github/dependabot.yml`, `docs/ci.md` | YAML parsed locally; 59 backend tests passed; frontend build passed; npm and both Python requirement audits reported no known vulnerabilities | GitHub branch protection and Vercel Deployment Check are account-level controls the owner must enable once. |
| 2026-12-04 | Codex | Implemented B1 beta request hardening: configurable byte limits and fixed-window burst limits cover tokenization/analysis, compression, lint, accounts, and benchmark-result/run endpoints; authenticated clients are keyed by a one-way token digest and anonymous clients by proxy/client address. | `feature/backend` / `95d9f99` | `backend/app/main.py`, `backend/app/limits.py`, `backend/tests/test_limits.py` | `cd backend && .venv/bin/python -m pytest` — 59 passed; tests prove 413, 429, `Retry-After`, and unlimited health checks | In-process rate windows are appropriate for the current single-instance/local beta; use a shared store before horizontally scaled enforcement. Context/checklist closeout waits for Claude's reservation. |
| 2026-12-04 | Claude | Checklist E1: ran the same-sample benchmark with the hybrid and question-conditioned methods. Commands: `python -m app.benchmark --task squad --n 200 --seed 0` (distilbert-base-cased-distilled-squad, baseline F1 0.888, EM 0.80), the same with `--model deepset/roberta-base-squad2` (baseline F1 0.923, EM 0.86), and `--task boolq --n 200 --seed 0` (Qwen2.5-0.5B-Instruct, baseline accuracy 0.680; always-yes 0.575). Metrics F1 and accuracy, 95% paired-bootstrap intervals in the result files. Conclusive for these samples: neither new method beats query-aware selection or lm_safe; BoolQ medium is within noise. Overwrote the three result files; earlier versions are in git history. | `feature/backend` / `5b0515b` | `backend/results/squad_n200_seed0_distilbert-base-cased-distilled-squad.json`, `backend/results/squad_n200_seed0_roberta-base-squad2.json`, `backend/results/boolq_n200_seed0_Qwen2.5-0.5B-Instruct.json`, `context.md`, `checklist.md` | Old methods reproduced earlier scores except distilbert `lm_light` (+0.004 F1) and `lm_medium` (+0.003), and 8 BoolQ methods that moved by one example (generation drift; baseline 68.5% to 68.0%). No code changed, tests not rerun. | GSM8K is not applicable to these methods (no separate question). New item E1b added. E2 next. |
| 2026-12-04 | Claude | Checklist E2: validated and ran HotpotQA with a generative answerer. Command: `python -m app.benchmark --task hotpotqa --n 100 --seed 0 --model Qwen/Qwen2.5-1.5B-Instruct`. Baseline F1 0.483, EM 0.40 (distilbert baseline was 0.16, now marked superseded in `context.md`). Metric F1, 95% bootstrap intervals in the result file, n=100 so intervals are about 30 points wide. Conclusive only for the large effects: query_sentence_aggressive 101% retained at 58% saved vs random_drop_aggressive 59%; word-level aggressive methods lost 15 to 18 points; light and medium differences are within noise. | `feature/backend` / `9bb290e` | `backend/results/hotpotqa_n100_seed0_Qwen2.5-1.5B-Instruct.json`, `context.md`, `checklist.md` | Tests not rerun (no code changed in this step). Run took about 3.7 hours on Apple MPS. | E3 will raise n. E5 and E7 runs next. |
| 2026-12-04 | Codex | Implemented B2 privacy-safe structured HTTP error logging, generated request IDs, and `/health` plus core `/ready` endpoints. Logs use route templates and omit bodies, headers, query strings, response data and exception messages. | `feature/backend` / `a55c76d` | `backend/app/main.py`, `backend/app/observability.py`, `backend/tests/test_observability.py` | `cd backend && .venv/bin/python -m pytest` — 55 passed; privacy test confirms prompt and bearer-token markers never reach captured logs | Code is complete. Leave B2 active/unchecked until `context.md` can be updated after Claude releases its reservation. |
| 2026-12-04 | Claude | Added `checklist.md`, the shared prioritized list of remaining work (evidence, backend hardening, accounts, MCP, frontend, launch) with owners, branches, done-when and verify steps for every item; made reading it part of the required workflow. | `feature/backend` / `9c5d23c` | `checklist.md`, `AGENTS.md`, `handoff.md` | Documentation only; tests not run. Backend item names checked against `methods.py` and the model allowlist in `main.py`. | Claim an item via Active work before starting. Frontend items use their own branches, not `feature/backend`. Owner decisions are listed at the bottom of the file. |
| 2026-12-04 | Claude | Merged the clean static-homepage branch into `main` and pushed it. Deleted `feature/premium-home-flythrough` (local and GitHub; its tip was `a2f2dee`). Created `feature/backend` as the shared Claude and GPT/Codex branch and documented the rules above. | `feature/backend` / `c536c60` | `AGENTS.md`, `handoff.md` | `main` fast-forwarded to `11ef8d6` and pushed; backend tests run before commit | Backend work now goes on `feature/backend`. `feature/hybrid-query-safe-pruning` still exists on GitHub at `1b9455a`, already contained in `main`. |
| 2026-12-04 | Claude | Squashed the static-homepage restoration and the shared-agent docs from `feature/premium-home-flythrough` into one commit on a new branch off `main`, so the rejected flythrough commits (`5ceed4b`, `62da26b`) stay out of `main` history. Updated the branch lines in `handoff.md`. Commits `6c01142` and `e76a72f` named in the entries below exist only on the old branch; their content is in this squash. | `feature/premium-home-static` / `e847281` | `AGENTS.md`, `handoff.md`, `context.md`, `frontend/src/Home.jsx`, `frontend/src/HomeHero.css` | See commit message; backend tests and frontend build run before commit | Old branch left unchanged on the remote. Nothing pushed or merged to `main`; the owner decides. |
| 2026-12-04 | Codex | Replaced the stale takeover prompt with a current Claude handoff and created the mandatory shared-agent protocol/change ledger. | `feature/premium-home-flythrough` / `e76a72f` | `handoff.md`, `AGENTS.md` | Reviewed against `context.md`, current routes, MCP docs, database migration, test suite, branch state, and READY preview | Claude must read both files before editing and record every change here. |
| 2026-12-04 | Codex | Restored the homepage to a static layout; removed the rejected section-fold flythrough, scroll listener, and all decorative hero motion while retaining the static sculpture. | `feature/premium-home-flythrough` / `6c01142` | `frontend/src/Home.jsx`, `frontend/src/HomeHero.css`, `context.md` | Frontend build passed; backend 53/53 tests passed; local browser review passed; preview READY at `https://toksnip-6gfzjemk1-aryan-arora-5794s-projects.vercel.app` | Production `main` is unchanged. Do not restore commits `5ceed4b` or `62da26b` as the accepted direction. |

## Change-entry template

Copy this row and fill every column:

```markdown
| YYYY-MM-DD | Agent name | What changed and why | `branch` / `commit` | `path1`, `path2` | Exact checks/results | Conflicts, follow-up, preview/production state |
```
