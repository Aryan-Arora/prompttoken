# Toksnip: the business side (2026-12-11)

What is built, what needs the owner's decision, and what waits. Written to work through together;
nothing here has been bought, signed up for, or switched on.

## Built and ready to use

| Piece | Where | Notes |
|---|---|---|
| API keys | Account page, `POST /account/api-keys` | Hashed, shown once, revocable, 10 per account |
| Usage-based API | `POST /v1/compress` | Same body as `/compress`; counts towards a free monthly allowance |
| Free allowance | `TOKSNIP_FREE_MONTHLY_TOKENS` (default 2,000,000 input tokens) | 429 with a clear message when used up; resets on the 1st |
| Savings dashboard | Account page, `GET /account/usage` | Tokens and money saved (at the user's own price per million tokens), per day, website and API |
| Python SDK | `sdk/python` (`toksnip-sdk`) | Wraps OpenAI and Anthropic clients; hosted or fully local |
| Prompt-cache friendly | `stable_prefix_chars`; the SDK leaves system prompts alone | Compression no longer breaks provider prefix caching |
| MCP everywhere | `pip`/`uvx` package, Docker image, macOS runtime | CI installs and calls it on Linux, Windows and macOS |

**Before this goes live:** apply `backend/migrations/002_api_keys_usage.sql` to the production Neon
database. Until then, the Savings and API keys panels show an error and `/v1/compress` returns 503;
everything else keeps working.

## Billing (roadmap item 16): proposal, not built

Billing needs a payment provider account in the owner's name (Stripe, or Lemon Squeezy/Paddle, which
also handle sales tax as merchant of record). That is the owner's to open.

Proposed tiers, using the usage counts that are already recorded:

| Tier | Price | API allowance | For |
|---|---|---|---|
| Free | $0 | 2M input tokens a month | Trying it, friends, students |
| Pro | about $9–15 a month | 50M input tokens | Individual developers |
| Team | per seat, plus usage | pooled | Small teams with pipelines |

"A share of savings" pricing is attractive to pitch but hard to bill honestly: savings depend on
the user's model price, which Toksnip does not see. Flat tiers with an allowance are simpler. Revisit
after friends have used it and we know typical monthly volumes.

To build when the owner decides: a `plans` column on the account, the allowance read from the plan
instead of one environment variable, a checkout link, and a webhook that updates the plan.

## Hosted ML compression (item 19): measured costs first

The website runs without the ML models (Vercel has no room for torch). The models that would help
most on the website are LLMLingua-2 (typed prompts, about 700 MB) and the small reranker (documents
at aggressive, about 130 MB). Running them means a separate server (a small GPU or a CPU box), which
costs money every month whether used or not, and the measured gain on typed prompts is about 16%.
Recommendation: wait until there are paying users asking for it. Plan day 8 measures the real
cost per request on the Mac first.

## Enterprise readiness (item 20)

| Item | State |
|---|---|
| Privacy page | Updated: usage counts, API keys, analytics, deletion, backups |
| Data retention | Saved work, usage counts and keys stay until deleted; account deletion removes all three; backups follow Neon's retention |
| Self-hosting | Docker image and pip package exist; the licence is the owner's choice (none is set) |
| SOC 2 | Not started. It is an audit by an outside firm, typically months of work and thousands of dollars; only worth it when a customer asks |
| Operator contact | `brand.js` still has no operator name or privacy email, so the legal pages show a draft banner |

## Not built, on purpose

- **An OpenAI-compatible proxy** (roadmap 18, second half). Users would send their provider keys and
  all their traffic through Toksnip's server: a large security and privacy responsibility. The SDK
  gives the same saving with keys staying on the user's machine.
- **Payments, domains, marketing, SOC 2**: need the owner's accounts and money.
