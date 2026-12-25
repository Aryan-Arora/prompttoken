# Account mutation security review

Reviewed 2026-12-04 for `https://toksnip.vercel.app` and the two local Vite origins. `https://toksnip.com` and `https://www.toksnip.com` were added to the same list on 2026-12-22.

## Result

Account API authentication uses an `Authorization: Bearer` Neon JWT. It does not use a browser cookie, so another site cannot submit an authenticated form by relying on ambient account credentials. Classic cookie-based CSRF is therefore not the primary risk.

As defense in depth, every browser-originated account mutation now checks `Origin` against the same exact allowlist used by CORS. An untrusted supplied origin receives 403 before saved data changes. Requests without an `Origin` remain valid so command-line, MCP, native, and other non-browser bearer-token clients continue to work.

The checked mutations are:

- `POST /account/runs`
- `DELETE /account/runs/{run_id}`
- `DELETE /account`
- `POST /account/shared-savings/code` and `DELETE /account/shared-savings` (2026-12-25)

Tests prove the production origins are accepted, an untrusted origin is rejected without invoking persistence, and a non-browser request remains accepted. CORS preflight tests cover the production and local origins.

## Remaining boundary

CORS and the account check share one list, `backend/app/origins.py`. Neon Auth keeps its own list under Auth → Configuration → Domains, so `https://toksnip.com` must be added there as well before launch. A stolen bearer token can still be used outside a browser, and an XSS bug on an allowed origin can act as the signed-in user; origin checks do not replace token protection, output escaping, dependency review, or a restrictive Content Security Policy.
