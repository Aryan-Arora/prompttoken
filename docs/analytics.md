# Analytics

Page views and feature use on the website, both cookieless and both without prompt text, plus savings that people
choose to share from their own computers:

1. **Page views**: Vercel Web Analytics (`@vercel/analytics` in `frontend/src/main.jsx`, hosted
   builds only). It starts counting once Web Analytics is switched on for the project in the Vercel
   dashboard (Project → Analytics → Enable). Free on the Hobby plan; Vercel's *custom events* need a
   paid plan, which is why feature use is counted separately.
2. **Feature use**: Toksnip's own daily counters (`backend/app/events.py`, `frontend/src/analytics.js`).

| Event | Properties kept |
|---|---|
| `compress` | method, level, Auto's route, saved % bucket (0, 1-9, 10-24, 25-49, 50-74, 75-100), warned yes/no, signed in yes/no |
| `compress_failed` | method, status (400, 413, 429, 503, 504, 5xx) |
| `analyze` | number of tokenizers (1, 2, 3, 4+), whether some were offline |
| `copy_result`, `sample_used` | page |
| `upload_file` | file type (txt, log, md, csv, json, pdf, docx, other) |
| `save_run` | analysis or compression |
| `sign_in_started`, `api_key_created` | none |

Anything not on this list is dropped by the server before storage. Rows are `(day, event, properties,
count)`: no account, IP address, cookie or device identifier. Nothing is sent in development, from the
Mac app, from Vercel preview deployments (their origin is not trusted), or when the browser has Do
Not Track or Global Privacy Control on.

## Setup (owner, once)

1. Apply `backend/migrations/003_product_events.sql` to the production database (additive: one new
   table). Until then events are accepted and silently dropped.
2. Set `TOKSNIP_ADMIN_TOKEN` in the Vercel project's environment variables to a long random value
   (at least 24 characters), e.g. `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
3. Optional: switch on Web Analytics in the Vercel dashboard for page views.

## Reading the numbers

```bash
curl -s -H "Authorization: Bearer $TOKSNIP_ADMIN_TOKEN" "https://toksnip.vercel.app/api/events/summary?days=30"
```

Returns totals per event, a breakdown by properties, and daily counts. Set `TOKSNIP_EVENTS=0` to stop
recording.

## Shared savings from people's computers

Opt-in, off by default (`backend/app/share.py`, described in [mcp.md](mcp.md)). `POST /shared-savings` stores daily
totals per computer and app in `shared_savings` (migration 009). Anyone can post to it, so the numbers are claims:

- they are never added to `usage_events` or to an account's own usage;
- a computer can report at most 5,000 runs and 50 million tokens per app and day, and at most a million per run;
- only the last 31 days are accepted, bodies are limited to 20 KB, and an address gets 10 requests a minute per server
  instance (Vercel can run several, so this slows abuse and does not stop it);
- the owner page shows how much of the total comes from the largest single computer.

To remove a computer whose numbers are clearly made up, find it with
`SELECT id_hash, sum(tokens_saved) FROM shared_savings GROUP BY 1 ORDER BY 2 DESC LIMIT 10;` and delete its row from
`shared_computers`; its totals go with it.

## The owner page

`https://toksnip.com/owner` shows people, tokens saved and a day-by-day view: the website and the API as counted by the
server, shared totals apart from them, and signed-out compressions as runs only. `GET /owner/savings` checks on the
server that the signed-in account is listed in `TOKSNIP_OWNER_USER_IDS`; everyone else gets a 404, and without the
variable nobody can read it. It takes account ids because sign-up does not verify email addresses.

Setup, once: create your account on the site, find its id in Neon
(`SELECT id, email, "createdAt" FROM neon_auth."user";`), set `TOKSNIP_OWNER_USER_IDS` to it in the Vercel project's
Production environment, and redeploy.
