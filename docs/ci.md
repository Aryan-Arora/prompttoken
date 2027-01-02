# CI and production gate

`.github/workflows/ci.yml` runs on every pull request, on `main`, and by hand from the Actions tab. A branch without a pull request is not checked. Its required jobs are:

- **Backend tests and dependency audit** — Python 3.13, the complete backend test suite, and `pip-audit` for the base and MCP requirements.
- **Frontend build and dependency audit** — clean npm install, production build, a high-severity production dependency audit, and the browser tests below.
- **Secret scan** — Gitleaks over the complete checked-out history.

The MCP install, PyPI and Docker jobs also run but are not required. Until 2027-01-02 every push to a pull request started the whole workflow twice; GitHub then cancelled one of the two macOS jobs for lack of a machine and showed the pull request as failed (#109, #120, #130) although every test had passed.

## Browser tests

`e2e/` opens the built site in Chrome, against the real API, a throwaway Postgres, and the same sign-in library Neon runs, and does what a person does: sign up, create and use an API key, compress, save, pay, change a password, delete the account, and open every public page by the routing rules in `vercel.json`. Only Dodo is played by the tests. They refuse a database that is not on the same machine.

To run them: install `backend/requirements.txt` in `backend/.venv`, create an empty local database named `toksnip_e2e` (or set `E2E_DATABASE_URL`), then

```bash
npm ci --prefix frontend && npm ci --prefix e2e
cd e2e && npm test                       # all, about a minute
npm test -- account                      # one file
npm test -- -g "deleting an account"     # one test
```

**Everything in the chosen database is erased at each run.** Chrome must be installed.

When a feature changes what a person sees or does, change or add the test in the same pull request. When a bug reaches the live site, first add a test that fails because of it. Do not loosen or remove a test only to make a change pass. A new page needs no new test: it is picked up from `frontend/src/search.js`.

What they cannot show: Dodo's own checkout page, Neon's hosted service and its settings, emails, Safari, and the live environment variables. `.github/workflows/smoke.yml` checks the live site every six hours and after each deploy.

Dependabot checks npm, pip, and GitHub Actions dependencies weekly.

Verification on 2026-12-04:

- Clean `feature/backend` run `47331248387` passed all three jobs.
- Throwaway run `47331489275` turned red when its backend suite contained a deliberate failing test. The throwaway branch was deleted after verification.

## Production protection

Repository and deployment settings are intentionally not represented by credentials in Git.

1. **Enabled 2026-12-04:** GitHub protects `main`, requires a pull request and the three jobs above, enforces the rules for administrators, requires resolved conversations, and prevents force-pushes and branch deletion.
2. **Pending the approved backend merge:** Vercel cannot import these checks until `.github/workflows/ci.yml` exists on the default branch. After the owner approves and merges `feature/backend`, add the GitHub Actions workflow as a required Production Deployment Check.
3. Keep Vercel authentication in protected environment secrets. Never add a Vercel token to this repository or pass it on a command line.

Until step 2 is enabled, GitHub blocks untested merges but Vercel is not yet a complete production gate.
