# Toksnip MCP server

Toksnip exposes local prompt analysis and compression previews over MCP. The server uses stdio, so the MCP host starts it as a local subprocess. Prompt text is processed by the selected Toksnip backend and is not forwarded by the MCP server.

Some tokenizer or model choices download vocabulary or model files from their provider on first use. Those downloads do not include the prompt text. The MCP tools declare this possible external access so clients do not confuse local prompt processing with guaranteed offline operation.

## Consent boundary

MCP does not provide a server with every keystroke typed into a chatbot. A host must choose to call a tool and supply the prompt. Toksnip supports automatic invocation for relevant prompt-analysis workflows, but it does not silently intercept composers.

`compress_prompt` is intentionally preview-only:

- it returns `requires_user_approval: true` and `approved_for_use: false`;
- it has no destination, chatbot, URL, or send parameter;
- the server provides no paste, replace, forward, or submit tool;
- clients are instructed to show the preview and ask before using it.

Tool annotations are hints, not a security boundary. The server enforces the boundary by exposing no transmission action at all.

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

The local plugin manifest is in `plugin/toksnip/`. Its `mcp.json` targets this repository checkout and uses `uv` to resolve the base and MCP dependencies on first launch. The initial startup can therefore take longer. Model-based methods remain optional and require the ML dependencies separately.

The repository-backed local plugin is suitable for development installs. A public release still needs a packaged runtime or installer so users do not need a source checkout or a preinstalled Python toolchain.

## The `auto` method

`compress_prompt` (and `POST /compress`) accept `method: "auto"`. It picks the method the benchmarks support for the prompt: repeated-line collapsing when the text looks like a log (also available as `method: "logs"`; no model; every distinct warning and error message is kept); sentence selection when a `query` is given; rule cleanup only for math-looking text; otherwise light word pruning with LLMLingua-2, whatever level was requested (downloaded on first use, about 700 MB; rule cleanup if the ML packages or model are missing). Sentences phrased as directives ("Never...", "Do not...", "Always...", "You must...") are locked automatically. At `level: "aggressive"` with a query, sentences are ranked by a small local reranking model (downloaded on first use, about 130 MB, English); other levels, and installs without it, match words. The reply carries `auto.route`, `auto.reason`, `auto.rules_locked` and, for question prompts, `auto.ranker` (`meaning` or `words`). The detection is a heuristic, so protect anything that matters with `protected_spans` and show the preview before using it.
