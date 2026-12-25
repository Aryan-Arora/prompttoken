# Hosted ML for typed prompts

Typed prompts save about 16% with LLMLingua-2 (it passed the instruction-following test, see
`docs/small-model.md`), but the website saves only about 1–5% on them, because the model needs torch
and 700 MB, which don't fit on Vercel. This is built so that switching it on is configuration only:

1. Run the scorer (`Dockerfile.ml`, `backend/app/ml_service.py`) on any small server.
2. Set two variables on the website's API in Vercel.

Pruning, protected text and the safety checks stay on the website. The scorer only returns
keep-probabilities, keeps nothing, and logs no text. If it is slow or down, the website falls back to
rule cleanup at once and doesn't try it again for 60 seconds, so an outage never slows requests. Prompts over 5,000 characters
are not sent: on the Fly.io server 5,000 characters took 1.7–2.1 s and 7,500 took 2.8–3.2 s, against the
3 s timeout (measured through toksnip.com, 2026-12-25).

## What it needs

| | |
|---|---|
| Memory | about 1.5 GB (2 GB machine) |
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
   - on Fly.io: `fly deploy -c fly.ml.toml --ha=false` builds it and runs one 2 GB machine near the
     website's API ($13.39 a month on Fly's price list, December 2026).
   It listens on port 8080; `GET /health` answers once the model is loaded (about 10–30 s).
4. In Vercel (the backend), set `TOKSNIP_ML_URL=https://<your scorer>` and `TOKSNIP_ML_TOKEN=<token>`.
   Optionally set `TOKSNIP_ML_TIMEOUT` (seconds, default 3).
5. Check: compress a typed prompt with Auto. The reply's `auto.route` is `lm` and the reason
   mentions LLMLingua-2.

To switch it off, remove `TOKSNIP_ML_URL`.

Self-hosting with Docker Compose: `docker compose --profile ml up -d` runs it next to the API.

## How it was checked

- Unit tests: the API uses the hosted scorer when configured, sends the token, refuses bad offsets,
  falls back within the timeout, and skips the server during the cool-down; the scorer refuses
  requests without the token.
- CI (`.github/workflows/ml-image.yml`): builds both images, runs the real model, checks a typed prompt
  takes the `lm` route through the API, then removes the scorer and checks the API falls back to rules.
