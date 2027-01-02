# Billing

Built, not switched on. Paid plans appear on the Account page once one payment provider is configured.
The owner chose Dodo Payments for dollars and rupees on 2026-12-25. Prices: Pro $12, Team
$39 a month. Visitors in India see and pay ₹499 and ₹3,000 instead (owner's decision, 2026-12-25), a localized price
set on the Dodo product. What a customer is charged is whatever the product in the provider's dashboard
says, so keep it equal to the labels here.

## What it does

| Piece | Where |
|---|---|
| Plans and allowances | `backend/app/billing.py` `plans()`: Free (2M API input tokens a month), Pro (50M) and Team (250M shared by up to 5 people); change with `TOKSNIP_FREE_MONTHLY_TOKENS`, `TOKSNIP_PRO_MONTHLY_TOKENS`, `TOKSNIP_TEAM_MONTHLY_TOKENS`, `TOKSNIP_TEAM_SEATS`, and the labels `TOKSNIP_PRO_PRICE_LABEL`, `TOKSNIP_TEAM_PRICE_LABEL` (and `_INR` versions) |
| Team seats | `backend/app/teams.py`: the owner creates single-use invite links (7 days); members join with their own accounts and share the owner's allowance (`/v1` checks the pooled use). Removing or leaving takes effect at once. Tables in `backend/migrations/006_teams.sql` |
| Rupees | Each visitor sees one price: rupees in India, dollars elsewhere. `/billing/plans` returns the country Vercel adds to the request (`x-vercel-ip-country`) and is never cached; without it the page uses the device time zone (`frontend/src/prices.js`). A link shows the other price. This is display only: Dodo reads the customer's billing country and charges the product's India price in rupees, with UPI. Dodo would convert the dollar price for other countries (£9.45 in the UK), so checkout asks for US dollars when the visitor's country is known and is not India. This needs Adaptive Currency switched on in Dodo; otherwise Dodo ignores it. The customer may still pick another currency on Dodo's page. (Razorpay still works for rupees, but the site uses it only when no dollar provider is configured.) Only plans whose price id is set are offered |
| Usage limit | `/v1/compress` checks the account's plan allowance (`usage.check_allowance`); 429 with a clear message when used up |
| Checkout | Account → Plan → Upgrade: `POST /account/billing/checkout` returns the provider's hosted checkout page |
| Manage billing | `POST /account/billing/portal`: the provider's own page for card changes, invoices and cancelling. Razorpay has no portal, so its subscribers get a Cancel plan button (`POST /account/billing/cancel`, cancels at the end of the paid period) |
| Webhooks | `POST /api/billing/webhook/stripe`, `/lemonsqueezy`, `/razorpay` and `/dodo`: signature checked, each delivery applied once, late out-of-order events ignored |
| Safety | Account deletion is refused while a paid plan still renews (it would keep charging a card nobody can manage) |
| Data | `subscriptions` and `billing_events` tables (`backend/migrations/004_billing.sql`). No card details: the provider keeps them |

Statuses: `active`, `trialing`, `past_due` (card being retried; Pro kept), `canceling` (cancelled,
paid until the period ends), `canceled`, `incomplete`, `on_hold` (Dodo paused a plan
after failed payments: no paid access, and no second checkout until it is fixed or cancelled). Pro is kept for 3 days past the period end in
case a renewal webhook is late.

## Which provider

- **Dodo Payments** (chosen) is a merchant of record that accepts individuals in India without a GSTIN,
  in rupees (UPI) and dollars. Published fees on 2026-12-25: 4% + 40¢, +1.5% outside the US, +0.5% for
  subscriptions; India domestic 4% + 15¢.
- **Lemon Squeezy** closed to new stores on 16 November 2026 and stops on 31 March 2027. Paddle is a *merchant of record*: it sells to the customer, charges VAT and
  sales tax, and pays you out. Simplest for an individual. Higher fees than Stripe.
- **Stripe**: lower fees, but you are the seller, so tax registration and invoices are yours, and
  Stripe does not accept sellers from every country on equal terms.

Stripe's own merchant-of-record product does not support businesses in India. Switching later is a
configuration change plus moving existing subscribers.

## Setup with Dodo Payments (owner)

Do this once in **test mode**, then again in live mode after Dodo has verified the account. Test and
live have separate products, keys and webhooks.

1. Products: create two monthly subscriptions, Pro $12 and Team $39 (USD). On each, set localized
   pricing to **by country** and add India (`IN`, INR): ₹499 for Pro, ₹3,000 for Team. Switch on
   tax-inclusive pricing, or tax is added on top and customers in India pay more than ₹499. Dodo's docs
   do not say whether that setting covers localized prices, so check the total at checkout (step 5).
   Copy each product id (`pdt_...`). If the India price is missing, Dodo does not warn: it charges the
   dollar price or its converted value.
2. Developer → API keys: create a key.
3. Developer → Webhooks: add `https://toksnip.com/api/billing/webhook/dodo`, select all
   `subscription.*` events plus `payment.succeeded`, and copy the signing key (`whsec_...`).
4. In Vercel set `DODO_PAYMENTS_API_KEY`, `DODO_PAYMENTS_WEBHOOK_KEY`, `DODO_PRODUCT_PRO`,
   `DODO_PRODUCT_TEAM`. For the live account also set
   `DODO_PAYMENTS_ENVIRONMENT=live_mode`; without it everything goes to Dodo's test mode. Use the
   Preview environment for test keys and Production for live ones. Redeploy.
5. Check the country rule: with an Indian billing address checkout must total ₹499 and offer UPI, and with
   a US one $12. Also try a US card with India chosen as the country: it should fail. Dodo staff
   wrote on their feedback board that an Indian billing country accepts only Indian-issued cards, which
   stops people abroad from taking the lower price; their docs do not state it.
   Then buy and cancel a plan. **Check first that the plan appears on the Account page.** We attach the
   account id to the checkout. If Dodo does not copy it to the subscription (its docs do not say), the
   first `payment.succeeded` webhook links the two. Neither path has run against Dodo itself yet.
   Test card `4242 4242 4242 4242`, expiry 06/32, CVC 123 (with an Indian address use `4576 2389 1277 1450`); test UPI id `success@upi`.
6. The database is shared by Preview and Production, so a test purchase gives that account a real plan.
   Vercel previews ask for a login, which blocks webhooks: add Vercel's
   `x-vercel-protection-bypass` secret to the test webhook address. Use your own account and cancel
   afterwards. Never leave test keys in Production: anyone could then
   get Pro with a test card.
7. When you refund a payment in full, also cancel the subscription in Dodo. A refund alone does not end
   the plan here.

Checkout stays closed until the API key, the webhook key and a Pro product are all set. The home page
shows "Choose Pro" and "Choose Team" from the start, also when `/billing/plans` is slow or fails. If
that reply lists no plan, because checkout was closed, the early access form returns.

## Setup with Razorpay, for rupees and UPI (owner)

Razorpay is for an Indian business receiving rupees; it needs KYC (PAN, bank account) before live mode.
An individual can onboard without GST or a current account (savings account route). Razorpay reviews the website first: set the contact variables in `docs/legal/README.md` so the Terms, Refunds, Shipping and Contact pages show real details.

1. In the Razorpay dashboard, enable Subscriptions and create two monthly plans in INR (for example
   ₹499 Pro and ₹3,000 Team). Copy their plan ids (`plan_...`).
2. Settings → API keys: create a key pair.
3. Settings → Webhooks: add `https://toksnip.vercel.app/api/billing/webhook/razorpay` with a secret,
   and tick the `subscription.*` events (authenticated, activated, charged, pending, halted,
   cancelled, completed, paused, resumed).
4. In Vercel set `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`,
   `RAZORPAY_PLAN_PRO`, `RAZORPAY_PLAN_TEAM`. Set the `_INR` price labels to match.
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
   `LEMONSQUEEZY_STORE_ID`, `LEMONSQUEEZY_VARIANT_PRO`, and `TOKSNIP_PRO_PRICE_LABEL` (e.g. "$12 a month").
5. Apply `backend/migrations/004_billing.sql` to the production database.

## Setup with Stripe (owner)

1. Product "Toksnip Pro" with a recurring monthly price; note the price id (`price_…`). Test mode first.
2. Developers → Webhooks: endpoint `https://toksnip.vercel.app/api/billing/webhook/stripe`, events
   `checkout.session.completed`, `customer.subscription.created`, `customer.subscription.updated`,
   `customer.subscription.deleted`; note the signing secret (`whsec_…`).
3. Settings → Billing → Customer portal: switch it on (cancel, update card, invoices).
4. In Vercel: `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `STRIPE_PRICE_PRO`, `TOKSNIP_PRO_PRICE_LABEL`.
5. Apply `backend/migrations/004_billing.sql`.

If several are configured, `TOKSNIP_BILLING_PROVIDER=dodo|stripe|lemonsqueezy` decides.

## Testing

`backend/tests/test_billing.py` and `test_billing_dodo.py` sign fake webhooks with test secrets and run a full lifecycle for
each provider against a disposable Postgres (checkout → active → cancelling → ended; duplicates,
forged signatures and late events). Before taking real money, run one purchase and one cancellation
in the provider's test mode against a Vercel preview.
