# Toksnip

<!-- mcp-name: io.github.Aryan-Arora/toksnip -->

Shorten the text you send to AI models without losing what matters: logs, documents with a question,
tool output. `toksnip-mcp` is a stdio MCP server for Claude, Cursor, VS Code and other MCP hosts.
Text is processed on your computer and is not sent anywhere.

Connect it to Claude Code and Cursor, and see it work on a sample log:

    uvx toksnip@latest setup              # or: pip install toksnip && toksnip setup

See what it saves on your own log or test output, without connecting anything:

    uvx toksnip try app.log
    npm test 2>&1 | uvx toksnip try -

See how many tokens it saved this week in Claude Code, Cursor and other tools on this computer:

    uvx toksnip@latest week               # --off stops counting, --clear deletes the counts

The counts stay in one small file on your computer: a time, the tool, the kind of text, token counts and
warning codes for each run. They never include the text, file names or commands. `TOKSNIP_STATS=off` also turns this off.

For other MCP tools, the server command is `uvx --from toksnip toksnip-mcp`. It works best on long logs,
test runs, build output and documents with a question; source code is kept as it is.

Tools: `compress_prompt`, `analyze_prompt`, `list_tokenizers`, and `read_file_compressed` /
`read_files_compressed`, which read a text, log, PDF or Word file and hand the model a shorter version,
so the full file never enters the conversation. Files are read only inside the folder the server was
started in (or `TOKSNIP_ALLOWED_DIRS`).

The GPT-4o/GPT-5, GPT-3.5/4, gpt-oss and Llama-style token counters work offline from the first run:
their vocabularies are inside the package. Other counters download once; `toksnip-prefetch` fetches
them all while you are online.

Website and docs: https://toksnip.com
