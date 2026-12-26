# Legal and policy pages

The website publishes six policy pages. Their text lives in `frontend/src/InfoPages.jsx`; that file is the single source, so edit it there and update the summary below.

| Page | Path | What it commits to |
|---|---|---|
| Terms and conditions | `/terms` | Operator and acceptance; 18+ or guardian consent; monthly plans that renew until cancelled; payments by Dodo Payments as merchant of record (₹ and $), no card or UPI data kept; price changes announced before they apply; acceptable use; you keep rights in your text; results must be checked; liability capped at 3 months of fees; Indian law; changes dated |
| Cancellation and refunds | `/refunds` | Cancel any time on the Account page, plan runs to the end of the paid period; full refund within 7 days of a first payment, for charges in error, for a plan not delivered, or the unused part if a plan is discontinued; other renewals not refunded for part months; reply within 2 business days; money back to the original method in 5–7 business days |
| Shipping and delivery | `/shipping` | Digital service, nothing shipped, no delivery fee; plan applied automatically, usually within a minute, at most 24 hours |
| Contact | `/contact` | Operator, email, address and phone from the build environment; reply within 2 business days |
| Privacy notice | `/privacy` | See `launch-review.md` |
| Security | `/security` | Private vulnerability reporting |

All are linked from the footer on every page and listed in `sitemap.xml` and `llms.txt`. The Account page shows "By upgrading you agree to the terms and the cancellation and refund policy" next to the upgrade buttons.

## Contact details (owner)

Nothing personal is stored in the repository. Set these in Vercel (Production) and redeploy:

| Variable | Shown as |
|---|---|
| `VITE_TOKSNIP_OPERATOR_NAME` | Operator name (your legal name, or the business name once registered) |
| `VITE_TOKSNIP_SUPPORT_EMAIL` | Billing and support email (falls back to the privacy email) |
| `VITE_TOKSNIP_PRIVACY_EMAIL` | Privacy and security email |
| `VITE_TOKSNIP_OPERATOR_ADDRESS` | Address on Contact and Terms |
| `VITE_TOKSNIP_CONTACT_PHONE` | Phone on Contact (optional) |
| `VITE_TOKSNIP_JURISDICTION` | City for the courts clause (optional) |

While the operator name or support email is missing, the legal pages show "Draft for local preview. Operator contact details are pending."

## Payment-provider review

Dodo Payments checks the website before activating live payments. It looks for: terms and conditions, a privacy policy, a cancellation and refund policy, a shipping or delivery policy, a contact page with a real name, email and address, and visible prices that match the products (the reviewer sees the price for their own country; tell them about the other). The pages above cover the policies. Before submitting:

1. Set the contact variables above and redeploy; open each page on the live site and check no "pending" text remains.
2. Set the price labels (`TOKSNIP_PRO_PRICE_LABEL`, `TOKSNIP_TEAM_PRICE_LABEL` and their `_INR` versions, see `../billing.md`) if they differ from the defaults, so the home page and Account page show the right prices.
3. Confirm the defaults that are business decisions: the 7-day first-payment refund, the 5–7 business day refund time, 2-business-day replies, the 3-month liability cap and the jurisdiction city. Change the text in `InfoPages.jsx` if you choose differently, and update the "Last updated" date (`LEGAL_UPDATED` in `frontend/src/brand.js`).

These pages are a practical draft for a small software business, not legal advice.
