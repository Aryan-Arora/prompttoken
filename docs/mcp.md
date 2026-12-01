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

## Tools

- `list_tokenizers`: discover the local tokenizer catalog.
- `analyze_prompt`: return token boundaries and lint findings without changing the prompt.
- `compress_prompt`: return a protected compression preview, diff, risk findings, and token savings.

The local plugin manifest is in `plugin/toksnip/`. Its `mcp.json` targets this repository checkout and uses `uv` to resolve the base and MCP dependencies on first launch. The initial startup can therefore take longer. Model-based methods remain optional and require the ML dependencies separately.

The repository-backed local plugin is suitable for development installs. A public release still needs a packaged runtime or installer so users do not need a source checkout or a preinstalled Python toolchain.
