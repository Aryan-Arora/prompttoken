# Toksnip

Local prompt token counting and compression previews. `toksnip-mcp` is a stdio MCP server for
Claude, Cursor, VS Code and other MCP hosts. Prompt text is processed on your computer and is not
sent anywhere; the tools only return previews.

    uvx --from "git+https://github.com/Aryan-Arora/prompttoken#subdirectory=backend" toksnip-mcp

Run `toksnip-prefetch` once while online to make every token counter work offline.
