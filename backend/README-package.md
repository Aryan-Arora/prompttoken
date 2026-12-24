# Toksnip

<!-- mcp-name: io.github.Aryan-Arora/toksnip -->

Shorten the text you send to AI models without losing what matters: logs, documents with a question,
tool output. `toksnip-mcp` is a stdio MCP server for Claude, Cursor, VS Code and other MCP hosts.
Text is processed on your computer and is not sent anywhere.

    uvx --from toksnip toksnip-mcp        # or: pip install toksnip && toksnip-mcp

Claude Code: `claude mcp add --scope user toksnip -- uvx --from toksnip toksnip-mcp`

Tools: `compress_prompt`, `analyze_prompt`, `list_tokenizers`, and `read_file_compressed` /
`read_files_compressed`, which read a text, log, PDF or Word file and hand the model a shorter version,
so the full file never enters the conversation. Files are read only inside the folder the server was
started in (or `TOKSNIP_ALLOWED_DIRS`).

The GPT-4o/GPT-5, GPT-3.5/4, gpt-oss and Llama-style token counters work offline from the first run:
their vocabularies are inside the package. Other counters download once; `toksnip-prefetch` fetches
them all while you are online.

Website and docs: https://toksnip.com
