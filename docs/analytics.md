# Analytics

Two layers, both cookieless and both without prompt text:

1. **Page views**: Vercel Web Analytics (`@vercel/analytics` in `frontend/src/main.jsx`, hosted
   builds only). It starts counting once Web Analytics is switched on for the project in the Vercel
   dashboard (Project → Analytics → Enable). Free on the Hobby plan; Vercel's *custom events* need a
   paid plan, which is why feature use is counted separately.
2. **Feature use**: Toksnip's own daily counters (`backend/app/events.py`, `frontend/src/analytics.js`).

| Event | Properties kept |
|---|---|
| `compress` | method, level, Auto's route, saved % bucket (0, 1-9, 10-24, 25-49, 50-74, 75-100), warned yes/no |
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
