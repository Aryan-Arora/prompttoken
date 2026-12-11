# Billing

Built, not switched on. Paid plans appear on the Account page once one payment provider is configured.
Nothing has been signed up for, and no price is fixed: the price is whatever you set in the
provider's dashboard.

## What it does

| Piece | Where |
|---|---|
| Plans and allowances | `backend/app/billing.py` `plans()`: Free (2M API input tokens a month) and Pro (50M); change with `TOKSNIP_FREE_MONTHLY_TOKENS`, `TOKSNIP_PRO_MONTHLY_TOKENS`, `TOKSNIP_PRO_PRICE_LABEL` |
| Usage limit | `/v1/compress` checks the account's plan allowance (`usage.check_allowance`); 429 with a clear message when used up |
| Checkout | Account → Plan → Upgrade: `POST /account/billing/checkout` returns the provider's hosted checkout page |
| Manage billing | `POST /account/billing/portal`: the provider's own page for card changes, invoices and cancelling |
| Webhooks | `POST /api/billing/webhook/stripe` and `/api/billing/webhook/lemonsqueezy`: signature checked, each delivery applied once, late out-of-order events ignored |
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
