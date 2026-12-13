# Releasing the packages

Three things are published from this repository:

| What | Where | Built by |
|---|---|---|
| `toksnip`: MCP server, local compression, offline token counting | PyPI | `packaging/pypi/build.py` (copies `backend/app` as `toksnip`, bundles the vocabularies) |
| `toksnip-sdk`: OpenAI/Anthropic wrappers for the API | PyPI | `sdk/python/pyproject.toml` |
| Docker image (API and MCP) | `ghcr.io/aryan-arora/toksnip` | `Dockerfile` |
| Docker image (LLMLingua-2 scorer, optional) | `ghcr.io/aryan-arora/toksnip-ml` | `Dockerfile.ml` |

`toksnip` also installs the `toksnip-logs` command; `toksnip-sdk` installs `toksnip-proxy`.
`docker-compose.yml` runs the API with Postgres (and the scorer with `--profile ml`) on your own server.

`.github/workflows/publish.yml` builds both packages, checks that the wheel's MCP server works with
empty caches and downloads switched off, and uploads. CI (`ci.yml`, job "PyPI package works offline")
runs the same check on every pull request, without uploading.

## One-time setup (owner)

1. Create accounts on pypi.org and test.pypi.org (two-factor sign-in is required).
2. On each site, under "Publishing", add a *pending trusted publisher* for `toksnip` and for
   `toksnip-sdk`: owner `Aryan-Arora`, repository `prompttoken`, workflow `publish.yml`, environment
   `pypi` (on TestPyPI: `testpypi`). No API token is created or stored.
3. In GitHub, Settings → Environments, create `pypi` and `testpypi`. Adding yourself as a required
   reviewer makes every upload wait for your click.
4. Choose a licence. The package is currently marked `LicenseRef-Proprietary`, because the repository
   has no licence file; change `license` in `packaging/pypi/build.py` and `sdk/python/pyproject.toml`
   if you pick an open-source one.

## Each release

1. Raise `version` in `backend/pyproject.toml` (and in `sdk/python/pyproject.toml` if the SDK changed).
2. Try it on TestPyPI: Actions → Publish → Run workflow → `testpypi`. Then
   `uvx --index-url https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ --from toksnip toksnip-mcp`.
3. Merge, then publish a GitHub release tagged `v<version>`. The workflow refuses a tag that does not
   match the version, uploads both packages (an unchanged SDK version is skipped) and pushes the image.

A version number can never be uploaded twice to PyPI, even after deleting it.

## Bundled vocabularies

`python -m app.prefetch --bundle` writes `backend/app/vocab/` (git-ignored, about 8.5 MB):
OpenAI's `o200k_base` and `cl100k_base` files as published for tiktoken (MIT; tiktoken checks their
SHA-256) and the TinyLlama tokenizer files (Apache 2.0, no weights). The wheel is about 3 MB.
`app/tokenizers.py` uses them when present; set `TOKSNIP_VOCAB_DIR` to point elsewhere.

## First release, step by step (about 20 minutes)

Everything is built and tested; only the accounts and the click are yours.

1. pypi.org → Register (turn on two-factor) → Your projects → Publishing → "Add a new pending
   publisher": PyPI project name `toksnip`, owner `Aryan-Arora`, repository `prompttoken`, workflow
   `publish.yml`, environment `pypi`. Repeat for `toksnip-sdk`.
2. Same on test.pypi.org with environment `testpypi` (optional but recommended).
3. GitHub → the repository → Settings → Environments → New environment `pypi` (and `testpypi`);
   add yourself under "Required reviewers".
4. Settings → Actions → General → Workflow permissions: keep "Read repository contents"; the publish
   workflow asks for `packages: write` itself for the Docker images.
5. Decide the licence (step 4 of the one-time setup above).
6. Dry run: Actions → Publish → Run workflow → `testpypi`, approve it, then try the `uvx` line above.
7. Release: `gh release create v0.2.0 --title "Toksnip 0.2.0" --notes "First release on PyPI: toksnip (MCP server, local engine, toksnip-logs) and toksnip-sdk (OpenAI/Anthropic wrappers, toksnip-proxy)."`
   Approve the `pypi` environment when GitHub asks. The packages appear on PyPI and the images on
   ghcr.io within a few minutes. Make the two ghcr.io packages public under the repository's
   Packages settings if you want `docker pull` to work without signing in.

