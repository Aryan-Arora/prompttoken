# Savings in dollars and the weekly email

## What users see

- **Account > Savings** shows money saved next to tokens saved. Users pick their model from a list
  of known prices (`backend/app/pricing.py`, the same table as the SDK) or type their own price.
  The choice is stored per account (`account_settings`, migration 005). The default is gpt-5 at
  $1.25 per million input tokens.
- **Weekly email** (opt-in checkbox under Savings): every Monday, "You saved $X with Toksnip this
  week", with the token count, the share removed, the number of compressions and a link to the
  dashboard. No email for a week with no compressions. One-click unsubscribe (RFC 8058) in every
  email. The address is stored only while the email is on.

Prices are third-party listings as of December 2026, labelled as estimates everywhere.

## Owner setup (nothing is sent until this is done)

1. Apply `backend/migrations/005_account_settings.sql` to the production database.
2. Create a Resend account (resend.com), verify a sending domain, and create an API key.
3. In Vercel, set:
   - `RESEND_API_KEY`
   - `TOKSNIP_EMAIL_FROM`, e.g. `Toksnip <hello@yourdomain>` (on the verified domain)
   - `CRON_SECRET`: a random string of 16+ characters. Vercel sends it to the cron job.
4. Deploy. `vercel.json` runs `GET /api/cron/weekly-email` every Monday at 09:00 UTC. To send by
   hand: `curl -H "Authorization: Bearer $CRON_SECRET" https://toksnip.vercel.app/api/cron/weekly-email`.
   The reply gives counts only: `{"sent": n, "skipped": n, "failed": n}`.

Until `RESEND_API_KEY` and `TOKSNIP_EMAIL_FROM` are set, the checkbox is hidden and the job sends nothing.
A failed send is not marked, so the next run tries again. Each run handles up to 200 accounts.
