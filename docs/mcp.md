# Toksnip MCP server

Toksnip exposes local prompt analysis and compression previews over MCP. The server uses stdio, so the MCP host starts it as a local subprocess. Prompt text is processed by the selected Toksnip backend and is not forwarded by the MCP server.

Some tokenizer or model choices download vocabulary or model files from their provider on first use. Those downloads do not include the prompt text. The MCP tools declare this possible external access so clients do not confuse local prompt processing with guaranteed offline operation.

## Install and connect

### One command for Claude Code, Codex and Cursor (from 0.3.0)

```bash
uvx toksnip@latest setup
```

It checks that the server starts, connects every one of the three it finds for all your projects, then
shows the saving on a built-in sample log and a sentence to paste into your assistant. Details:

- Claude Code: runs `claude mcp add --scope user`. Undo with `claude mcp remove toksnip -s user`.
- Codex: runs `codex mcp add`, which covers its terminal, editor and desktop versions. An entry you already have is
  kept. Undo with `codex mcp remove toksnip`.
- Cursor: adds one entry to `~/.cursor/mcp.json` and keeps the rest of the file. An entry you already
  have is never changed, and a file that is not plain JSON is left alone with the entry printed instead.
  Cursor does not document which folder it starts a server in, so the entry lets Toksnip read your home
  folder (never secret-looking files). Narrow it with `TOKSNIP_ALLOWED_DIRS` in that entry.
- `--commands` (or answering yes when asked) also switches on `run_command_compressed`, described below.
- `uvx toksnip try FILE` shows the saving on your own log; `npm test 2>&1 | uvx toksnip try -` does the
  same for a command. Neither sends anything.
- Setup asks whether to share your token savings (see below). Without an answer, for example in a script, it stays off.

Start with a long log, a test run or build output. Source code is kept as it is, so it saves nothing.
Asking for `toksnip-sample.log` through `read_file_compressed` reads the built-in sample in any project.

### Choose before you send: Ctrl+G (from 0.4.0)

The model has already been sent whatever you paste, so an MCP tool is too late to save it. `toksnip shortcut on` (setup
asks, and the default is no) makes **Ctrl+G** in Claude Code show the prompt you typed, with collapsed pastes written
out, next to a shorter version. Enter takes the short one, `k` keeps the long one, `e` opens your own editor. Nothing
is sent until you press Enter in Claude Code. Shortening runs on your computer.

- How: it sets `VISUAL` under `env` in `~/.claude/settings.json`, the documented setting behind Ctrl+G. The editor you
  had is remembered in `TOKSNIP_EDITOR`; Git and other programs that start an editor from Claude Code still get it.
  `toksnip shortcut off` puts everything back. Another key: bind `chat:externalEditor` in Claude Code's `/keybindings`.
- Codex: Ctrl+G works the same way, but Codex reads `VISUAL` from your shell only. Start it with
  `VISUAL="uvx --from toksnip~=0.4 toksnip edit" codex`. Setup does not change your shell.
- Cursor: no such shortcut in its chat box, and its hooks can stop a prompt but not change it.

### Files Claude Code opens by itself (from 0.4.0)

Off unless you run `toksnip auto on`. That adds a hook (`app/claude_hook.py`) that runs after Claude Code's Read tool opens a `.log`, `.out`, `.err`,
`.trace`, `.txt`, `.md`, `.markdown`, `.rst` or `.pdf` file, and gives the model the shortened text instead.
`toksnip auto off` removes it; `toksnip auto` shows whether it is on.

- Logs: repeats collapsed, every distinct warning and error kept. Documents: cut only when your message is one short,
  narrow question; for "summarise", "fix the typos" or "what are the main risks" the whole text goes through.
- Left alone: under 6,000 characters, savings under 20%, source code, `CLAUDE.md`, `requirements.txt` and similar, and any read
  where Claude asks for exact lines or pages. The first line tells Claude what was cut and how to get the original.
- A PDF loses its images and layout. Files over Claude Code's own size limit get a pointer to `read_file_compressed`.
- Not covered: text you paste and files named with `@`, which Claude Code sends in full. Use Ctrl+G for a paste, and
  leave out the `@` for a file.
- If anything fails, Claude gets the full file.

### Tokens saved this week (from 0.3.0)

`uvx toksnip@latest week` prints the tokens saved since Monday, per day and per tool (Claude Code, Codex, Cursor,
the Mac app), and last week's total. `--off` stops counting, `--on` starts it again and `--clear` deletes the counts.

- Counted: `read_file_compressed`, `read_files_compressed`, `run_command_compressed` and the Loki and Datadog tools.
  Saved means the full text minus the shortened text, in GPT-4o tokens. It is not a bill, and it does not
  subtract the tool descriptions each conversation carries.
- Not counted: `compress_prompt` (the conversation already paid for that text), the built-in sample log and
  `toksnip try`.
- Kept in one SQLite file on the computer (`app/local_stats.py`): `~/Library/Application Support/Toksnip/stats.db`
  on macOS, `%LOCALAPPDATA%\Toksnip` on Windows, `~/.local/share/toksnip` elsewhere. Each run stores a time,
  the tool's name, the kind of text, token counts and warning codes, for a year. Never text, file names or
  commands. Nothing leaves the computer unless you switch on sharing.
- `TOKSNIP_STATS=off` turns counting off, and `TOKSNIP_STATS_DB` moves the file.

### Share your savings (from 0.3.0, off unless you say yes)

`toksnip setup` asks once whether to share your token savings. `toksnip share` shows whether it is on and prints the
exact next message. `toksnip share on`, `off` and `delete` change it; `delete` also removes what this computer sent.

- Sent: totals per UTC day and app, from the moment you agreed: runs and tokens saved. The app is one of
  `claude-code`, `codex`, `cursor`, `mac-app` or `other`; an unknown tool's own name is never sent. A random id for
  the computer keeps a day from being counted twice, and the server stores only its hash.
- Never sent: prompts, code, file names, commands, warning codes or the Toksnip version.
- When: in the background after a run or when the server starts, at most once an hour. If it fails or is slow, the tool
  carries on and the totals go with a later try. After 31 days unsent totals are dropped.
- `toksnip share connect CODE`, with a code from your account page, also shows the totals there.
- `DO_NOT_TRACK=1` or `TOKSNIP_SHARE=off` keeps sharing off. Claude Code, Codex and Cursor may not pass your shell's
  variables to the server, so to stop sharing that is already on, use `toksnip share off`.

### By hand (copy and paste)

Install from PyPI, any platform. With [uv](https://docs.astral.sh/uv/) there is nothing to install
first; `uvx` fetches and runs it:

```bash
uvx --from toksnip toksnip-mcp
```

or with pip (Python 3.11+): `pip install toksnip`, which adds the `toksnip-mcp` command.

The PyPI package carries the GPT-4o/GPT-5, GPT-3.5/4, gpt-oss and Llama-style vocabularies, so those
counters work offline from the first run, with no `toksnip-prefetch`.

Other ways: `pip install ./backend` from a checkout, the latest code with
`uvx --from "git+https://github.com/Aryan-Arora/prompttoken#subdirectory=backend" toksnip-mcp`, the
Docker image (`docker build -t toksnip .`, then `docker run -i --rm toksnip toksnip-mcp`), or the standalone Apple
Silicon runtime below. CI installs the package and calls every tool on Linux, Windows and macOS, and
runs the Docker image with networking switched off.

Then add it to your tool (uvx form; after `pip install toksnip` use just `toksnip-mcp` as the command):

| Tool | Where | Snippet |
|---|---|---|
| Claude Code | terminal | `claude mcp add toksnip -- uvx --from toksnip toksnip-mcp` |
| Codex | terminal | `codex mcp add toksnip -- uvx --from toksnip toksnip-mcp` |
| Claude Desktop | Settings → Developer → Edit config | `{"mcpServers": {"toksnip": {"command": "uvx", "args": ["--from", "toksnip", "toksnip-mcp"]}}}` |
| Cursor | `~/.cursor/mcp.json` | `{"mcpServers": {"toksnip": {"command": "uvx", "args": ["--from", "toksnip", "toksnip-mcp"]}}}` |
| VS Code | `.vscode/mcp.json` | `{"servers": {"toksnip": {"type": "stdio", "command": "uvx", "args": ["--from", "toksnip", "toksnip-mcp"]}}}` |

**Offline.** The OpenAI counters (o200k, cl100k, harmony) and the Llama-style counter are bundled in
the standalone runtime and the Docker image. Anything else downloads its vocabulary once; run
`toksnip-prefetch` (or `python -m app.prefetch`) while online to fetch them all. Offline, a missing
counter returns a clear message naming the fix instead of a generic tool error.

**Tools that actually save tokens.** Compressing text the model already holds cannot save
anything: the model paid for it once and pays again, as output, to send it to the tool. So the
server also reads the long text itself, and only the shortened version enters the conversation:

- `read_file_compressed(path, query?, level?, tail_lines?)`: text, logs, Markdown, CSV, JSON, PDF and
  .docx. Logs keep every distinct warning and error and unusual values; with `query`, only the
  sentences that answer it stay. Reply: one summary line, then the text (plain text, because JSON
  escaping of line breaks costs tokens).
- `read_files_compressed(paths, query?)`: up to 20 files at once.
- `loki_logs_compressed` and `datadog_logs_compressed`: fetch logs from Loki or Datadog, compacted. Listed only when
  their credentials are in the server's environment; see [log-integrations.md](log-integrations.md).
- `run_command_compressed(command, cwd?, timeout_seconds?)`: runs a command (no shell) and returns its
  output compacted, keeping every error. **Off by default**; enable it with
  `TOKSNIP_ENABLE_COMMANDS=1`, for example `claude mcp add toksnip -e TOKSNIP_ENABLE_COMMANDS=1 -- toksnip-mcp`.

Files are read only inside `TOKSNIP_ALLOWED_DIRS` (separated by `:` on macOS and Linux, `;` on
Windows), or the folder the host started the server in (the home folder if that is `/`). Secret-looking
files (`.env`, keys, `.ssh`, `.aws` and similar) are never read, and symlinks cannot point outside.

Measured (`python -m app.mcp_savings`, `results/mcp_file_tool_savings.json`): what the conversation
pays with the tool (the tool call plus its reply) against the model reading the file itself. 8 LogHub
logs, one real `pytest -v` run and a document with a question: 33.6% fewer tokens in total; Spark log
90%, HDFS 57%, pytest output 48%, document 37%, OpenSSH 1%. Against the old way (paste, then call
`compress_prompt`), which cost more than not using Toksnip at all, the saving is much larger.

**Short replies.** `compress_prompt` returns the compressed text, counts, risks and warnings by default,
about the size of the prompt itself. The word-by-word comparison made replies about three times
longer than the prompt, so it is only sent with `detail: "full"`.

**Prompt caching.** `stable_prefix_chars: N` keeps the first N characters (a system prompt, say)
byte-for-byte, so a provider's prompt cache, which matches an exact prefix, still hits; the reply's
`cache.prefix_intact` confirms it.

## Check a Registry build before release

The [VS Code manifest parser](https://github.com/microsoft/vscode/blob/efda38e70c05a91a89e6d8261990aa2463b935bd/src/vs/platform/mcp/common/mcpManagementService.ts#L148-L153) launches a versioned PyPI package by its package name. Both `toksnip` and `toksnip-mcp` start the same stdio server in the 0.2.1 candidate. Keep the explicit command above for users of 0.2.0.

From the repository root with the build and MCP dependencies installed, run the following in a POSIX shell. The local wheel supplies the unreleased version. Dependencies can download during installation.

```sh
python packaging/pypi/build.py
version=$(python -c 'import tomllib; print(tomllib.load(open("backend/pyproject.toml", "rb"))["project"]["version"])')
UV_FIND_LINKS="$PWD/packaging/pypi/dist" UV_NO_CACHE=1 python backend/scripts/smoke_mcp.py --all-default-counters uvx "toksnip@$version"
UV_FIND_LINKS="$PWD/packaging/pypi/dist" UV_NO_CACHE=1 python backend/scripts/smoke_mcp.py uvx --from "toksnip==$version" toksnip-mcp
```

The checks compare the MCP handshake with the checkout version and require a compression preview awaiting user approval. After publishing, repeat without `UV_FIND_LINKS` to verify the public package in a fresh environment.

## Consent boundary

MCP does not provide a server with every keystroke typed into a chatbot. A host must choose to call a tool and supply the prompt. Toksnip supports automatic invocation for relevant prompt-analysis workflows, but it does not silently intercept composers.

`compress_prompt` is intentionally preview-only:

- it returns `requires_user_approval: true` and `approved_for_use: false`;
- it has no destination, chatbot, URL, or send parameter;
- the server provides no paste, replace, forward, or submit tool;
- clients are instructed to show the preview and ask before using it.

Tool annotations are hints, not a security boundary. The server enforces the boundary by exposing no transmission action at all. The only thing the server itself sends to Toksnip is the daily totals above, and only after you agree.

## Install for development

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-mcp.txt
```

Model-based compression additionally needs `requirements-ml.txt`. Rule-based compression and the default tokenizers do not.

Start the stdio server through an MCP host with:

```bash
cd backend
.venv/bin/python -m app.mcp_server
```

The process waits for MCP messages on stdin and writes protocol messages to stdout. Do not run it as a normal interactive CLI.

## Build the standalone macOS runtime

The first no-Python distribution targets Apple Silicon Macs running macOS 14 or later, matching the desktop product's current support. Build it on an Apple Silicon Mac with `uv` installed:

```bash
./mcp-runtime/build-macos.sh
```

The builder creates:

- `mcp-runtime/dist/Toksnip-MCP-macos-arm64/` — unpacked runtime;
- `mcp-runtime/dist/Toksnip-MCP-macos-arm64.tar.gz` — distributable archive;
- `mcp-runtime/dist/Toksnip-MCP-macos-arm64.tar.gz.sha256` — SHA-256 checksum.

After extracting the archive, the user runs `./install.sh`. It installs the bundled runtime and a `toksnip-mcp` command under the user's local directories. It prints the installed plugin path but deliberately does not edit an MCP host's configuration. Re-running the installer moves the prior installation to a timestamped backup instead of deleting it.

The bundle includes CPython, the MCP SDK, tokenizer support, the Toksnip backend, and cached OpenAI encoding tables. It does not include Torch, datasets, or language-model weights. Rule-based and query sentence compression work; LM, question-LM, and hybrid methods require the optional ML installation and are not part of this initial standalone runtime.

The generated archive is a development build. Before public release, complete Developer ID signing, notarization, multi-platform builds, and a third-party license notice review.

## Tools

- `list_tokenizers`: discover the local tokenizer catalog.
- `analyze_prompt`: return token boundaries and lint findings without changing the prompt.
- `compress_prompt`: return a protected compression preview, diff, risk findings, and token savings.

With `TOKSNIP_ENABLE_BENCHMARKS=1` in the server's environment (off by default, because four more tool
descriptions cost about 590 tokens in every conversation), and a repository checkout, which has the
recorded results:

- `list_benchmark_results(task?)`: recorded runs with dataset, sample size, seed, answer model and date.
- `get_benchmark_result(name, examples?)`: baseline, scores, tokens saved, quality retained and 95%
  confidence intervals for each method; `examples` adds affected examples.
- `start_benchmark(task, n, seed, model?, tokenizer?)`: run one on this computer. Needs
  `requirements-ml.txt`, downloads a dataset and models, and writes a result file.
- `get_benchmark_run(run_id)`: progress, then the result's name.

Every reply carries `evidence_scope`: the figures describe a benchmark dataset, never the quality of a
single prompt.

The local plugin manifest is in `plugin/toksnip/`. Its `mcp.json` targets this repository checkout and uses `uv` to resolve the base and MCP dependencies on first launch. The initial startup can therefore take longer. Model-based methods remain optional and require the ML dependencies separately.

The repository-backed local plugin is suitable for development installs. A public release still needs a packaged runtime or installer so users do not need a source checkout or a preinstalled Python toolchain.

## The `auto` method

`compress_prompt` (and `POST /compress`) accept `method: "auto"`. It picks the method the benchmarks support for the prompt: repeated-line collapsing when the text looks like a log (also available as `method: "logs"`; no model; every distinct warning and error message is kept); sentence selection when a `query` is given; rule cleanup only for math-looking text; otherwise light word pruning with LLMLingua-2, whatever level was requested (downloaded on first use, about 700 MB; rule cleanup if the ML packages or model are missing). Sentences phrased as directives ("Never...", "Do not...", "Always...", "You must...") are locked automatically. At `level: "aggressive"` with a query, sentences are ranked by a small local reranking model (downloaded on first use, about 130 MB, English); other levels, and installs without it, match words. Matching works in English and other Latin-letter languages, Hindi, Marathi, Bengali, Assamese, Gujarati, Punjabi, Odia, Telugu, Kannada, Malayalam, Chinese, Arabic, Russian and Greek, when the question is in the language of the text; otherwise nothing is cut (`docs/evidence.md`, 6n). The reply carries `auto.route`, `auto.reason`, `auto.rules_locked` and, for question prompts, `auto.ranker` (`meaning` or `words`). The detection is a heuristic, so protect anything that matters with `protected_spans` and show the preview before using it.
