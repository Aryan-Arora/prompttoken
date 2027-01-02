# Privacy and terms launch review

The in-product notice and preview terms cover the local Mac app, self-hosting, and the current optional hosted account flow. They remain a launch draft, not legal advice. A public managed service still needs verified operator contact, provider-retention details, and review for the actual launch markets.

## Verified in this branch

| Area | Current behavior | Code |
| --- | --- | --- |
| Prompts | Analyze and Compress share in-memory editor state. Requests send text, selections, and settings to the configured backend. The endpoints compute responses without writing a prompt history. | `frontend/src/App.jsx`, `Analyze.jsx`, `Compress.jsx`, `backend/app/main.py` |
| Benchmarks | Browser session storage keeps the active run ID so the interface can resume polling. Backend results are saved as JSON and can include examples from the benchmark datasets and model outputs. | `frontend/src/Benchmark.jsx`, `backend/app/main.py`, `backend/app/benchmark.py`, `backend/app/security.py` |
| Mac | The app uses a nonpersistent WebKit store, a loopback service, and an HTTP-only session cookie. Its Uvicorn access log is disabled. | `desktop/Toksnip.swift`, `desktop/server.py` |
| Downloads | Tokenizer, model, and dataset files can be fetched and cached by dependencies. Hugging Face libraries may send usage telemetry depending on configuration. | `backend/app/tokenizers.py`, `lm_pruner.py`, `benchmark.py` and [Hugging Face telemetry settings](https://huggingface.co/docs/huggingface_hub/en/package_reference/environment_variables#hf_hub_disable_telemetry) |
| Shared savings | Off by default. If someone agrees in `toksnip setup` or runs `toksnip share on`, their computer sends daily totals (day, app, runs, tokens saved) with a random id. The server stores a hash of the id and no IP address. `toksnip share delete` erases them. | `backend/app/share.py`, `shared_savings.py`, `backend/migrations/009_shared_savings.sql` |
| Contact | The build reads the operator and privacy mailbox from environment variables. GitHub Issues is for public technical reports. | `frontend/src/brand.js`, `frontend/src/InfoPages.jsx` |
| Account deletion | The Profile page requires the exact confirmation text, then reauthenticates the current password before any deletion. The backend deletes the stored account data first and the Neon Auth sign-in last (`backend/app/identity.py`). If a step fails, the database rolls back both the stored data changes and the sign-in deletion. The user can retry. | `frontend/src/Profile.jsx`, `AuthContext.jsx`, `backend/app/routes.py`, `saved_runs.py` |
| Browser mutations | Account APIs use bearer JWTs rather than ambient cookies. Browser-originated mutations also require an exact trusted `Origin`; non-browser bearer clients may omit `Origin`. | `backend/app/origins.py`, `docs/account-security.md` |

## Decisions before a public managed launch

1. Confirm the publishing operator and a private role-based privacy/support address. Establish who answers requests, how the relevant rights are handled, and which regulator contacts are appropriate for the launch markets.
2. Inventory actual hosting, proxies, monitoring, support mail, third-party downloads, analytics, and billing if introduced. For each, confirm data, purpose, legal basis where applicable, recipients, processing regions, access, deletion and retention. Confirm roles and transfer arrangements against contracts.
3. Verify production prompt handling, error and access logs, the Neon backup-retention window, and every cookie and storage write. The current notice says deleted data may remain in infrastructure backups until their retention period expires; replace this general statement with the verified period before launch. Assess legal requirements for any proposed nonessential tracking before enabling it.
4. Decide and verify the email-verification policy in Neon Managed Better Auth. The current code does not claim that unverified users are blocked from saving.
5. Review the terms against the launch model and markets. Confirm who can use the service, customer data rights, third-party licenses, and, if selling, the actual price, renewal, cancellation, and refund arrangements. Preserve mandatory customer protections.
6. Approve effective dates and the publishing build configuration. Read the rendered footer links and notices on the actual deployment. Keep private requests out of the public issue tracker.

## Primary references

- [European Union GDPR, Articles 12–14, EUR-Lex](https://eur-lex.europa.eu/legal-content/ENG/ALL/?uri=celex%3A32016R0679) and [UK ICO guidance on privacy information](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/individual-rights/the-right-to-be-informed/what-privacy-information-should-we-provide/). These describe transparency and required disclosures where the relevant law applies.
- [UK ICO guidance on storage and access technologies](https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/guidance-on-the-use-of-storage-and-access-technologies/how-do-we-comply-with-the-pecr-rules/). Assess actual storage and purpose before relying on an exception or introducing analytics.
- [India Ministry of Electronics and Information Technology, Digital Personal Data Protection Rules 2025](https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf). Check territorial applicability and phased commencement for the chosen launch model.
- [GOV.UK guidance on distance and online selling](https://www.gov.uk/online-and-distance-selling-for-businesses). Paid online sales can require disclosures before purchase where applicable. Confirm rules separately for each target market.
