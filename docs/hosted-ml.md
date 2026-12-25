# Hosted models for typed prompts and documents

Typed prompts save about 16% with LLMLingua-2 (it passed the instruction-following test, see
`docs/small-model.md`), but the website saves only about 1–5% on them, because the model needs torch
and 700 MB, which don't fit on Vercel. The same server also runs the small reranker that picks sentences by
meaning for documents with a question, at the aggressive setting only: that is where it passed its test,
keeping 2.9 points more answer quality than word matching on SQuAD (`docs/evidence.md`).

This is built so that switching it on is configuration only:

1. Run the scorer (`Dockerfile.ml`, `backend/app/ml_service.py`) on any small server.
2. Set two variables on the website's API in Vercel.

Pruning, protected text and the safety checks stay on the website. The scorer only returns
scores, keeps nothing, and logs no text. If it is slow or down, the website falls back at once (rule
cleanup for typed prompts, word matching for documents) and doesn't try that model again for 60 seconds,
so an outage never slows every request. The two models cool down separately. Documents over 400 sentences
or 60,000 characters are not sent and keep word matching.

## What it needs

The typed-prompt figures were measured on a Mac and scaled; nothing has been measured on a rented server yet.

| | |
|---|---|
| Memory | about 1 GB at peak with both models, measured on a Mac CPU (2 GB machine) |
| CPU | 2 vCPUs: roughly 0.1 s per typed prompt, 0.5–0.8 s for 300–400 words |
| GPU | none |
| Cost | commonly about $10–30 a month for such a machine (check current prices) |
| Licence | the model is Apache-2.0 (Microsoft changed it from non-commercial in April 2024) |

## Switch it on (owner)

1. Pick a host that runs a Docker image on an always-on 2 GB machine (Fly.io, Render, Railway, a
   Hetzner or DigitalOcean server…). Machines that sleep add a cold start of tens of seconds, during
   which the website simply uses rule cleanup.
2. Create a random token: `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
3. Deploy the image with `ML_TOKEN=<token>`:
   - from a release: `ghcr.io/aryan-arora/toksnip-ml:<version>` (published by `publish.yml`), or
   - build it: `docker build -f Dockerfile.ml -t toksnip-ml .`
   It listens on port 8080; `GET /health` answers once the model is loaded (about 10–30 s).
4. In Vercel (the backend), set `TOKSNIP_ML_URL=https://<your scorer>` and `TOKSNIP_ML_TOKEN=<token>`.
   Optionally set `TOKSNIP_ML_TIMEOUT` (seconds for a typed prompt, default 3) and
   `TOKSNIP_ML_RANK_TIMEOUT` (seconds for one ranking of a document, default 6; a document needs two).
5. Check: compress a typed prompt with Auto. The reply's `auto.route` is `lm` and the reason
   mentions LLMLingua-2. Then compress a document with a question at Aggressive: `auto.ranker` is `meaning`.
   Before the public site uses the server, say in the privacy policy where it is hosted, because typed
   text then passes through that company's machine.

To switch it off, remove `TOKSNIP_ML_URL`.

## On Fly.io

`fly.ml.toml` holds the settings: one always-on `shared-cpu-2x` machine with 2 GB in Ashburn, Virginia. At
Fly's prices on 2026-12-25 that is about $13.40 a month ($4.39, plus $6 for each extra GB of memory) before
traffic. It needs a card on the account: on welcome credit Fly stops every machine after 5 minutes. Shared CPUs
can be slowed down under steady load, so measure the times after the first deploy.

From the repository root, after `fly auth login`:

```bash
fly apps create toksnip-ml
fly secrets import -a toksnip-ml --stage   # type ML_TOKEN=<token>, Return, then Ctrl-D
fly deploy -c fly.ml.toml --ha=false
curl https://toksnip-ml.fly.dev/health
```

Use the token from step 2 above, and the same one in Vercel. Never commit it. `--ha=false` creates one machine
instead of two.

Self-hosting with Docker Compose: `docker compose --profile ml up -d` runs it next to the API.

## How it was checked

- Unit tests: the API uses the hosted scorer when configured, sends the token, refuses bad offsets,
  falls back within the timeout, and skips the server during the cool-down; the scorer refuses
  requests without the token.
- CI (`.github/workflows/ml-image.yml`): builds both images, runs the real model, checks a typed prompt
  takes the `lm` route and a document is ranked by meaning through the API, then removes the scorer and checks the API falls back to rules and word matching.
