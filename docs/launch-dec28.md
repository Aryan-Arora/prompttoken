# Friends launch, after 28 December 2026

What was built for it, what the owner still has to do, and a short guide to send to friends.

## What changed for launch (three pull requests)

1. **Engine fixes** (`feature/launch-engine-fixes`), found by the 1,000-customer simulation of 2026-12-14:
   - Instructions in a support-bot or RAG prompt are locked: role lines, "Answer only from…", "If … say …",
     "Never reveal…", format and length limits, and everything before a `Context:`-style header.
   - Greetings, thank-yous and "can you help me" sentences are removed whole; no more "And thank you."
   - The result is never longer than the input; if it would be, the text comes back unchanged.
   - "I", "Um" and the first word of list items are no longer flagged as lost names. Sentence selection
     (documents with a question) no longer warns about the names in sentences it dropped on purpose.
   - Short prompts that save under 3% get an "already lean" note instead of a bare 0%.
   - Support prompts full of prices are no longer mistaken for maths problems.
2. **Reliability** (`feature/launch-reliability`): a Feedback box stored in Postgres (migration 008), a
   migration runner (`python -m app.migrate`) run by GitHub on every new migration, and a live-site check
   every six hours that emails the owner (through GitHub) when it fails.
3. **Website** (`feature/launch-website`): one-click examples (log, document + question, support-bot
   prompt), a Get started page with a one-line Claude Code / Cursor install, a Download button, the
   Feedback button, home page buttons that lead to the log example, and the privacy notice entry for
   feedback.

## Owner steps (about an hour)

1. Merge the three pull requests (engine fixes first).
2. In GitHub → Settings → Secrets and variables → Actions, add `DATABASE_URL` (the Neon connection
   string), then run the "Database migrations" workflow once. It creates `schema_migrations` and applies
   008. Without the secret the workflow does nothing.
3. Check `TOKSNIP_ADMIN_TOKEN` is set in Vercel (24+ characters); read feedback with
   `curl -H "Authorization: Bearer $TOKSNIP_ADMIN_TOKEN" https://toksnip.vercel.app/api/feedback`.
4. Give the contact details for the legal pages (Terms, Refunds, Shipping, Contact, Privacy): set `VITE_TOKSNIP_OPERATOR_NAME`, `VITE_TOKSNIP_SUPPORT_EMAIL`, `VITE_TOKSNIP_PRIVACY_EMAIL` and `VITE_TOKSNIP_OPERATOR_ADDRESS` in Vercel and redeploy; see `docs/legal/README.md`.
5. Sign up on the live site, compress, save, reopen and delete one result. This is the one flow the
   automated check cannot do.
6. Turn on Vercel Web Analytics (one click in the Vercel project).
7. Optional: run the frontier-model test (`docs/frontier-eval.md`, about $0.29–$1.48 on your key).

## Known limits to tell friends about

- With a question, sentences are matched to it **by shared words** on the live site. A question worded
  differently from the document ("internet was down" vs "outage") can lose the answer. The fix is the
  meaning-based model on a server, which is the hosting decision still open.
- Short, direct prompts save little. Code and maths are left alone on purpose.
- Only English has been tested for word-level changes; other languages get light cleanup.

## Message to send friends

> I built Toksnip: it shrinks the long text you send to AI (logs, documents, pasted context) and shows
> exactly what it removed. Try it in a minute: https://toksnip.vercel.app/start
>
> If you use Claude Code or Cursor, the "Claude Code and Cursor" step on that page takes five minutes,
> then ask it to read a log with Toksnip.
>
> Please hit the Feedback button (bottom right) for anything broken or confusing. Honest is better.
