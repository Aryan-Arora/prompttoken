# Toksnip

<!-- mcp-name: io.github.Aryan-Arora/toksnip -->

Shorten the text you send to AI models without losing what matters: logs, documents with a question,
tool output. `toksnip-mcp` is a stdio MCP server for Claude, Codex, Cursor, VS Code and other MCP hosts.
Text is processed on your computer and is never sent to Toksnip.

Connect it to Claude Code, Codex and Cursor, and see it work on a sample log:

    uvx toksnip@latest setup              # or: pip install toksnip && toksnip setup

See what it saves on your own log or test output, without connecting anything:

    uvx toksnip try app.log
    npm test 2>&1 | uvx toksnip try -

Setup also offers a shortcut: Ctrl+G in Claude Code shows the prompt you typed next to a shorter one, and you choose
which to send (`uvx toksnip@latest shortcut on`). To have long logs and documents that Claude Code opens shortened
without asking, run `uvx toksnip@latest auto on`; it is off until you do.

See how many tokens it saved this week in Claude Code, Codex, Cursor and other tools on this computer:

    uvx toksnip@latest week               # --off stops counting, --clear deletes the counts

The counts stay in one small file on your computer: a time, the tool, the kind of text, token counts and
warning codes for each run. They never include the text, file names or commands. `TOKSNIP_STATS=off` also turns this off.

You can choose to share your savings, so Toksnip can see how much it helps. Setup asks; it is off unless you say yes.
Then daily totals go to Toksnip: the day, which app, how many runs and how many tokens were saved, with a random id for
the computer. Never your text, file names or commands.

    uvx toksnip@latest share              # is it on, and exactly what is sent; add on, off or delete to change it

`DO_NOT_TRACK=1` or `TOKSNIP_SHARE=off` keeps it off too.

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
