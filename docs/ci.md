# CI and production gate

`.github/workflows/ci.yml` runs on every push and pull request. Its required jobs are:

- **Backend tests and dependency audit** — Python 3.13, the complete backend test suite, and `pip-audit` for the base and MCP requirements.
- **Frontend build and dependency audit** — clean npm install, production build, and a high-severity production dependency audit.
- **Secret scan** — Gitleaks over the complete checked-out history.

Dependabot checks npm, pip, and GitHub Actions dependencies weekly.

Verification on 2026-12-04:

- Clean `feature/backend` run `47331248387` passed all three jobs.
- Throwaway run `47331489275` turned red when its backend suite contained a deliberate failing test. The throwaway branch was deleted after verification.

## One-time production protection

Repository and deployment settings are intentionally not represented by credentials in Git. The repository owner must configure these controls once:

1. In GitHub, protect `main`, require a pull request, prevent direct pushes, and require all three jobs above before merge.
2. In Vercel, add the GitHub Actions workflow as a required Deployment Check for Production, or disable automatic production assignment and promote only a staged production deployment after the checks pass.
3. Keep Vercel authentication in protected environment secrets. Never add a Vercel token to this repository or pass it on a command line.

Until those account-level settings are enabled, the workflow is a quality signal but not a complete production gate.
