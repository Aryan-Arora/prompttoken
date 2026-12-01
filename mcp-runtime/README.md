# Toksnip MCP for Apple Silicon

This archive contains a standalone Toksnip MCP server for Apple Silicon Macs running macOS 14 or later. It bundles CPython and its runtime dependencies; installing it does not require a source checkout or a system Python installation.

## Install

1. Verify the adjacent checksum file before extracting the archive:

   ```bash
   shasum -a 256 -c Toksnip-MCP-macos-arm64.tar.gz.sha256
   ```

2. Extract the archive and run:

   ```bash
   ./Toksnip-MCP-macos-arm64/install.sh
   ```

The default installation is `~/.local/share/toksnip-mcp`, with a command link at `~/.local/bin/toksnip-mcp`. The installer prints the plugin directory to add through your MCP host. It does not edit a host configuration or send prompt text anywhere.

Reinstalling moves the prior runtime to a timestamped backup. Set `TOKSNIP_MCP_INSTALL_DIR` and `TOKSNIP_MCP_BIN_DIR` to choose different locations.

## Consent behavior

Toksnip can analyze and prepare a compressed preview when an MCP host invokes it. It cannot silently observe every composer keystroke. The server exposes no paste, replace, forward, submit, URL, or destination action. A compression result is marked as preview-only and requires user approval before use.

Some tokenizer choices can download tokenizer files from their provider on first use. Those downloads do not include the prompt text.

## Included methods

The standalone runtime supports prompt analysis, rule-based compression, and query-aware sentence compression. Torch, datasets, and language-model weights are not bundled, so LM, question-LM, and hybrid compression are unavailable in this small distribution.

## Release status

This is a development build. It has not been Developer ID signed or notarized, and the project has not completed a third-party license notice review. Do not publish it as a general release until those steps are complete.
