# Toksnip launch checklist

Last updated: 2026-12-03

## Launch recommendation

Target a **public beta in 5 working days** (earliest 2026-12-09) if the scope is the hosted Analyze, rule/query compression, evidence browser, optional accounts, and local MCP download. A private alpha can open in **2 working days** after the two remaining P0 integrations are verified. A fully production-hardened release with hosted model-backed pruning, account lifecycle automation, and operational controls is **10–15 working days**.

The dates assume one focused engineering stream, prompt-compression positioning, and no billing in the first beta.

## P0 — required before public beta

- [x] Deploy the Vite frontend and FastAPI backend together on Vercel.
- [x] Route SPA deep links to the frontend and `/api/*` to FastAPI.
- [x] Provision Neon Postgres and apply the `prompt_runs` migration.
- [x] Add optional Neon Auth UI and JWT-protected saved-run endpoints.
- [x] Keep Analyze and Compress usable without an account.
- [x] Store prompt text only after the user explicitly chooses **Save to account**.
- [x] Add delete controls for individually saved results.
- [x] Keep secrets and generated environment files out of Git.
- [x] Redirect hosted tokenizer caches to Vercel's writable `/tmp` filesystem.
- [x] Ship recorded benchmark evidence in the hosted build and keep new benchmark jobs local-only until durable workers exist.
- [x] Verify the Neon account email and add `https://toksnip.vercel.app` as an allowed Auth origin.
- [ ] Complete one production signup → Analyze → Save → reopen → delete flow.
- [x] Label LM/Qwen/hybrid methods local-only and disable them in the hosted selector unless durable inference is explicitly configured.
- [ ] Add email verification to public signup or document the chosen account-verification policy.
- [x] Add a complete account deletion path, including saved prompt data and the Neon Auth identity.
- [ ] After deploying the transaction change, verify deletion using a disposable account. In an isolated database, simulate a failure at the identity step and confirm saved work, keys and connected computers remain. Never inject failures into production.
- [ ] Configure a real privacy/support role email and complete `docs/legal/launch-review.md`.

## P1 — reliability and trust

- [ ] Add request-size limits and rate limiting for public Analyze, Compress, account, and benchmark routes.
- [ ] Add structured error logging and uptime/error alerts for the frontend, FastAPI, and Neon operations.
- [x] Add production smoke tests for anonymous Analyze, rule/query Compress and protected spans (`backend/scripts/smoke_prod.py`).
- [ ] Add production smoke tests for auth, save, reopen, and delete (needs a test account).
- [x] Check `protected.intact === protected.total` on every reply in the production smoke tests.
- [ ] Add database retention and backup/restore decisions to the privacy notice.
- [x] Add CSRF/origin review for account operations; repeat the exact-origin check after the final custom domain is chosen.
- [ ] Pin and review the beta `@neondatabase/auth` dependency before the stable launch.
- [ ] Run dependency and secret scans in CI; block deploys when tests or the production build fail.
- [ ] Put preview deployments behind checks and require review before production promotion.

## P1 — product readiness

- [x] State clearly which compression methods run locally and which run on hosted infrastructure.
- [ ] Show a first-run explanation of protected spans and the risk heuristic.
- [ ] Ensure no single-prompt UI claims measured answer quality; link only to benchmark evidence.
- [ ] Add an MCP install page with supported hosts, consent-first behavior, and platform availability.
- [ ] Publish reproducible benchmark methodology with baselines, sample sizes, seeds, and confidence intervals.
- [ ] Finish the usable HotpotQA rerun and larger multi-seed comparisons before making broader quality claims.
- [ ] Add a feedback path and a small set of privacy-safe product events, or explicitly launch without analytics.

## P2 — after beta

- [ ] Build signed/notarized MCP runtimes for macOS and packages for Linux and Windows.
- [ ] Persist benchmark jobs outside process memory and add durable progress/retry handling.
- [ ] Add organization workspaces, team controls, quotas, and billing only after usage patterns are known.
- [ ] Benchmark hosted latency, cold starts, database connection behavior, and concurrency under load.
- [ ] Add a custom domain and update Neon trusted origins, legal pages, CORS, and smoke tests for it.

## Five-day beta plan

1. **Day 1 — Auth and hosted runtime:** verify Neon, configure the production origin, finish the full account flow, and close the tokenizer-cache regression.
2. **Day 2 — Hosted scope:** decide and implement the model-method boundary; add account deletion and signup verification behavior.
3. **Day 3 — Security and operations:** rate limits, request limits, logging, alerts, dependency/secret scans, and CI gates.
4. **Day 4 — Product and legal:** final privacy/support contact, method labeling, MCP install documentation, and production browser tests.
5. **Day 5 — Release candidate:** run the complete checklist, fix release blockers, freeze claims to verified evidence, and open the public beta.
