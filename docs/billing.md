# Billing

Built, not switched on. Paid plans appear on the Account page once one payment provider is configured.
Nothing has been signed up for, and no price is fixed: the price is whatever you set in the
provider's dashboard.

## What it does

| Piece | Where |
|---|---|
| Plans and allowances | `backend/app/billing.py` `plans()`: Free (2M API input tokens a month), Pro (50M) and Team (250M shared by up to 5 people); change with `TOKSNIP_FREE_MONTHLY_TOKENS`, `TOKSNIP_PRO_MONTHLY_TOKENS`, `TOKSNIP_TEAM_MONTHLY_TOKENS`, `TOKSNIP_TEAM_SEATS`, and the labels `TOKSNIP_PRO_PRICE_LABEL`, `TOKSNIP_TEAM_PRICE_LABEL` (and `_INR` versions) |
| Team seats | `backend/app/teams.py`: the owner creates single-use invite links (7 days); members join with their own accounts and share the owner's allowance (`/v1` checks the pooled use). Removing or leaving takes effect at once. Tables in `backend/migrations/006_teams.sql` |
| Rupees | Visitors in India see ₹ prices and pay through Razorpay (UPI Autopay, cards, netbanking); everyone else sees $ and pays through Stripe or Lemon Squeezy. Each currency offers only the plans whose price id is set |
| Usage limit | `/v1/compress` checks the account's plan allowance (`usage.check_allowance`); 429 with a clear message when used up |
| Checkout | Account → Plan → Upgrade: `POST /account/billing/checkout` returns the provider's hosted checkout page |
| Manage billing | `POST /account/billing/portal`: the provider's own page for card changes, invoices and cancelling. Razorpay has no portal, so its subscribers get a Cancel plan button (`POST /account/billing/cancel`, cancels at the end of the paid period) |
| Webhooks | `POST /api/billing/webhook/stripe`, `/lemonsqueezy` and `/razorpay`: signature checked, each delivery applied once, late out-of-order events ignored |
| Safety | Account deletion is refused while a paid plan still renews (it would keep charging a card nobody can manage) |
| Data | `subscriptions` and `billing_events` tables (`backend/migrations/004_billing.sql`). No card details: the provider keeps them |

Statuses: `active`, `trialing`, `past_due` (card being retried; Pro kept), `canceling` (cancelled,
paid until the period ends), `canceled`, `incomplete`. Pro is kept for 3 days past the period end in
case a renewal webhook is late.

## Which provider

- **Lemon Squeezy** (or Paddle) is a *merchant of record*: it sells to the customer, charges VAT and
  sales tax, and pays you out. Simplest for an individual. Higher fees than Stripe.
- **Stripe**: lower fees, but you are the seller, so tax registration and invoices are yours, and
  Stripe does not accept sellers from every country on equal terms.

Check each one's current fees and whether it accepts sellers where you live before choosing.
Recommendation for a solo founder: a merchant of record such as Lemon Squeezy. Both are implemented; switching later is a configuration
change plus moving existing subscribers.

## Setup with Razorpay, for rupees and UPI (owner)

Razorpay is for an Indian business receiving rupees; it needs KYC (PAN, bank account) before live mode.
An individual can onboard without GST or a current account (savings account route). Razorpay reviews the website first: set the contact variables in `docs/legal/README.md` so the Terms, Refunds, Shipping and Contact pages show real details.

1. In the Razorpay dashboard, enable Subscriptions and create two monthly plans in INR (for example
   ₹499 Pro and ₹2,999 Team). Copy their plan ids (`plan_...`).
2. Settings → API keys: create a key pair.
3. Settings → Webhooks: add `https://toksnip.vercel.app/api/billing/webhook/razorpay` with a secret,
   and tick the `subscription.*` events (authenticated, activated, charged, pending, halted,
   cancelled, completed, paused, resumed).
4. In Vercel set `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`,
   `RAZORPAY_PLAN_PRO`, `RAZORPAY_PLAN_TEAM`, and the labels `TOKSNIP_PRO_PRICE_LABEL_INR`,
   `TOKSNIP_TEAM_PRICE_LABEL_INR` to match your prices.
5. Apply `backend/migrations/006_teams.sql`, test in Razorpay test mode, then switch to live keys.

For dollars, also create a Team price in Stripe (`STRIPE_PRICE_TEAM`) or Lemon Squeezy
(`LEMONSQUEEZY_VARIANT_TEAM`). A plan without a price id is simply not offered.

## Setup with Lemon Squeezy (owner)

1. Create a store; create a product "Toksnip Pro" with a monthly subscription variant. Use test mode
   first.
2. Settings → API: create an API key. Note the store id and the variant id.
3. Settings → Webhooks: URL `https://toksnip.vercel.app/api/billing/webhook/lemonsqueezy`, a signing
   secret of your choice, events `subscription_created`, `subscription_updated`,
   `subscription_cancelled`, `subscription_resumed`, `subscription_expired`, `subscription_paused`,
   `subscription_unpaused`.
4. In Vercel, Environment Variables: `LEMONSQUEEZY_API_KEY`, `LEMONSQUEEZY_WEBHOOK_SECRET`,
   `LEMONSQUEEZY_STORE_ID`, `LEMONSQUEEZY_VARIANT_PRO`, and `TOKSNIP_PRO_PRICE_LABEL` (e.g. "$9 a month").
5. Apply `backend/migrations/004_billing.sql` to the production database.

## Setup with Stripe (owner)

1. Product "Toksnip Pro" with a recurring monthly price; note the price id (`price_…`). Test mode first.
2. Developers → Webhooks: endpoint `https://toksnip.vercel.app/api/billing/webhook/stripe`, events
   `checkout.session.completed`, `customer.subscription.created`, `customer.subscription.updated`,
   `customer.subscription.deleted`; note the signing secret (`whsec_…`).
3. Settings → Billing → Customer portal: switch it on (cancel, update card, invoices).
4. In Vercel: `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `STRIPE_PRICE_PRO`, `TOKSNIP_PRO_PRICE_LABEL`.
5. Apply `backend/migrations/004_billing.sql`.

If both are configured, `TOKSNIP_BILLING_PROVIDER=stripe|lemonsqueezy` decides.

## Testing

`backend/tests/test_billing.py` signs fake webhooks with test secrets and runs a full lifecycle for
each provider against a disposable Postgres (checkout → active → cancelling → ended; duplicates,
forged signatures and late events). Before taking real money, run one purchase and one cancellation
in the provider's test mode against a Vercel preview.
