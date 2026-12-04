# CI and production gate

`.github/workflows/ci.yml` runs on every push and pull request. Its required jobs are:

- **Backend tests and dependency audit** — Python 3.13, the complete backend test suite, and `pip-audit` for the base and MCP requirements.
- **Frontend build and dependency audit** — clean npm install, production build, and a high-severity production dependency audit.
- **Secret scan** — Gitleaks over the complete checked-out history.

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
