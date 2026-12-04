# Toksnip handoff for Claude

Updated: 2026-12-04 (Asia/Kolkata)

## Start here

1. Read `AGENTS.md`, then `context.md`, then `README.md`.
2. Confirm `context.md` contains `## BoolQ results`. If it does not, stop: the checkout is stale.
3. Run `git status --short --branch` and `git log -8 --oneline --decorate` before editing.
4. Run the relevant tests before and after a change.
5. Record every change in the shared ledger in `AGENTS.md` and update `context.md` whenever a completed change affects product or engineering state.

## Product

Toksnip is a developer tool, product UI, local API, and consent-first MCP server for prompt analysis and compression. It shows tokenization, previews compression, preserves protected spans byte-for-byte, and measures quality only through benchmark runs. The MCP server never pastes, replaces, forwards, or submits a prompt; it returns a preview that requires the user's approval.

Architecture direction is decided: build a developer tool with a stable service boundary that supports both the product UI and the local MCP adapter. Do not reopen this decision before ordinary backend work. Ask the owner before a major architecture refactor or a materially different product direction.

## Repository and current branches

- Repository: `https://github.com/Aryan-Arora/prompttoken`
- Production branch: `main`
- Production `main` at handoff: `1b9455a`
- Current working branch: `feature/premium-home-static` (one squashed commit on top of `main` `1b9455a`; created 2026-12-04 so the rejected motion commits never reach `main`)
- Original experiment branch: `feature/premium-home-flythrough` (kept unchanged for reference; its history contains the rejected commits, so do not merge it directly)
- Static preview: `https://toksnip-6gfzjemk1-aryan-arora-5794s-projects.vercel.app`
- Production: `https://toksnip.vercel.app`

The 3D flythrough experiments (`5ceed4b`, `62da26b`) were rejected because the page planes looked like flashcards. Commit `6c01142` removes the flythrough and all scroll-driven section transforms. The homepage is static again, with the sculpture retained as static hero artwork. Do not merge the rejected motion commits to `main` as the desired frontend direction; merge `feature/premium-home-static` instead.

## Working system

- FastAPI backend in `backend/`
- React + Vite frontend in `frontend/`
- Shared framework-independent prompt services in `backend/app/services.py`
- Stdio MCP server in `backend/app/mcp_server.py`
- Neon Auth JWT verification in `backend/app/auth.py`
- Neon/Postgres saved runs in `backend/app/saved_runs.py`
- Database migration in `backend/migrations/001_prompt_runs.sql`
- Recorded benchmark results in `backend/results/`
- Standalone Apple Silicon MCP packaging work in `mcp-runtime/`

Verification on 2026-12-04:

- Frontend production build passes.
- Backend: 53 tests pass on Python 3.13.5.
- Static homepage was checked locally at desktop and the normal app viewport.
- Preview deployment is READY.

## Compression and evidence status

Implemented methods:

- Rule cleanup
- DistilGPT-2 LM pruning
- Risky-word-safe LM pruning
- Query-aware sentence selection
- Qwen2.5-0.5B question-conditioned pruning
- Hybrid query-aware sentence selection plus safe word pruning

The `/compress` API and MCP tool expose `rules`, `lm`, `query`, `question_lm`, and `hybrid`. Hosted UI keeps model-heavy methods local-only unless explicitly enabled.

Recorded evidence, all limited to the documented sample/model/seed:

- SQuAD: query-aware selection retained roughly 91–93% F1 at about 30% savings.
- GSM8K: LM pruning retained 29% accuracy at about 36% savings; protecting numbers/names did not rescue reasoning.
- BoolQ: medium query-aware and safe pruning showed no measurable loss; aggressive word pruning hurt.
- Security: unprotected pruning deleted safety rules; protected spans remained intact.
- HotpotQA recorded result is unusable because its extractive baseline F1 is 0.16. A 20-example Qwen2.5-1.5B pilot reached 0.398 F1/0.30 EM, but the full rerun is not complete evidence.

Never report quality retained for one prompt. Always show the baseline, sample size, seed, answer model, metric, and confidence interval for benchmark claims.

## Backend checklist

### Launch blockers

- Complete same-sample benchmark runs for `question_lm_safe_*` and `hybrid_*` against existing methods.
- Finish the full HotpotQA baseline with Qwen2.5-1.5B; run compression only if the baseline is usable.
- Verify Neon production settings: trusted origins, email verification, token/JWKS behavior, retention, and account deletion.
- Add an account-deletion backend path and decide whether saved prompt data is deleted immediately or after a documented retention period.
- Add rate limits and request-size/timeout safeguards to public analysis, compression, account, and result endpoints.
- Add structured error logging and health/readiness endpoints without logging prompt bodies or auth tokens.
- Add CI that runs the 53 backend tests and the frontend build before production deployment.

### Product/backend hardening

- Separate route definitions, benchmark job orchestration, and result persistence currently mixed in `backend/app/main.py`.
- Replace in-memory benchmark jobs if remote/durable execution becomes a product requirement; hosted Vercel runs are intentionally disabled today.
- Add integration tests against a disposable Postgres database for the real `prompt_runs` migration and CRUD behavior.
- Review CORS configuration for deployed origins; local origins are currently explicit in FastAPI.
- Add pagination and metadata-only listing for saved runs before account histories become large.
- Define API versioning and freeze the public contract before third-party MCP/product integrations depend on it.

### MCP release

- Build and smoke-test the standalone runtime on a clean Apple Silicon Mac.
- Add Developer ID signing and notarization.
- Review third-party licences and ship notices/checksums.
- Decide Windows/Linux distribution and host-specific setup documentation.
- Keep compression preview-only; never add a paste/send tool without a new explicit product decision.

### Research after launch blockers

- Run larger `n` and multiple seeds after same-sample comparisons.
- Add a task router that avoids destructive pruning for math/numeric-heavy prompts.
- Revisit the GSM8K noise floor with a stronger answer model.
- Add LongBench only after the existing evaluation pipeline is stable.

## Non-negotiable invariants

- `protected.intact` must equal `protected.total`; protected text is copied byte-for-byte.
- Never deduplicate sentences that differ in negations, numbers, or names.
- Quality retained is benchmark-only, never a single-prompt claim.
- Do not publish placeholder dollar savings as real pricing.
- Report negative and inconclusive results honestly.
- Update both API sides and `context.md` when the contract changes.
- Never commit secrets, API keys, tokens, personal data, `.env` contents, or prompt data.
- Work on a branch. Ask the owner before pushing or merging to `main`.

## Commands

```bash
cd backend
.venv/bin/python -m pytest
.venv/bin/uvicorn app.main:app --port 8000

cd frontend
npm install
npm run dev
npm run build
```

Model benchmarks additionally require `backend/requirements-ml.txt`. MCP development requires `backend/requirements-mcp.txt`.
