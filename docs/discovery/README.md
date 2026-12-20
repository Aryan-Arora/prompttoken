# Measuring Toksnip discovery

## Which page answers which question?

| User need | Public route | What someone can verify |
|---|---|---|
| Reduce a prompt or protect a rule | /compress | Compare edits and inspect preserved spans |
| Compare tokenizers | /analyze | Run the same text through available counters |
| Shorten a server log | /log-compressor | Compare 56 synthetic lines with the full output and two diagnostic lines |
| Connect a coding assistant | /mcp | Switch between uvx and pip and check client settings |
| Check instruction following | /research#prompts | Compare absolute scores with the baseline and paired intervals |
| Understand tool overhead | /research#mcp | Inspect the ten-input total and the excluded description cost |
| Build an integration | /docs#api | See the request fields and approval boundary |

The original HTML is the source of truth. The optional [plain-text directory](../../frontend/public/llms.txt) helps readers find the same URLs. It grants no permissions or ranking guarantees. [Google's AI search guidance](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide) emphasizes useful, crawlable pages and original information.

## Before launch

On 2026-12-20, a small public web search found the [SDK package](https://pypi.org/project/toksnip-sdk/) for both “Toksnip MCP server for Claude Code” and “Toksnip prompt compression benchmarks”. The returned results did not include the Toksnip site for either query. Three checks without the brand about compressing logs, measuring instruction following and reducing file tokens in Cursor surfaced no Toksnip results. These observations cover a single search sample. They cannot establish keyword demand, search rank or AI citation rates.

The existing production host still returned HTML for robots.txt and sitemap.xml on that date. After release, run the following commands from the repository root.

```sh
cd frontend
node scripts/measurements.mjs
node scripts/check-seo.mjs https://toksnip.vercel.app
```

Verify public URLs using Google Search Console and Bing Webmaster Tools. Review actual crawler requests and any WAF blocks against provider guidance. [OAI-SearchBot](https://developers.openai.com/api/docs/bots) and [Claude-SearchBot](https://support.claude.com/en/articles/8896518-does-anthropic-crawl-data-from-the-web-and-how-can-site-owners-block-the-crawler) serve search purposes. Treat training access separately. Do not grant privileged access based on a user-agent string. Preview pages are intentionally protected.

To refresh a study, select a public immutable revision, compare the three source files and evaluator code, then update the revision in `frontend/scripts/measurements.mjs`. Run `node scripts/measurements.mjs --write` from frontend, review all summary text for drift, run the comparison again without the flag, and rebuild. Do not add raw log data or prompt content.

## Monthly measurement

Use the ten [fixed questions](questions.json) in separate fresh conversations with web search enabled. Record the product, model if known, language, region and search mode in the system label. Keep the same settings and questions across months. Do not supply the expected URL or add the brand to unbranded questions.

```sh
node docs/discovery/score.mjs --template "system-model-region-search" > /tmp/toksnip-review.json
# Fill in the observations locally, then run
node docs/discovery/score.mjs /tmp/toksnip-review.json
```

Set mentioned to true or false. Record one supporting first-party URL, or null if absent. Strip tracking parameters. Mark accurate true or false only when there is a checkable Toksnip claim. Leave it null otherwise. Leave an unanswered row entirely null. Review source links manually. A name in an answer does not establish a citation. Compare citations per answered question and errors per reviewed answer within each group. An answer claiming automatic chat insertion, guaranteed quality or universal log savings is inaccurate.

Report [Bing AI Performance](https://blogs.bing.com/webmaster/2026/2/Introducing-AI-Performance-in-Bing-Webmaster-Tools-Public-Preview/), search impressions, clicks and aggregate referral visits separately. Keep customer text, account data, keys, conversation URLs and raw analytics exports out of Git. This tool scores observations locally. It never contacts a model or schedules a job.

## MCP Registry release handoff

The [listing draft](server.draft.json) matches [Toksnip 0.2.1 on PyPI](https://pypi.org/project/toksnip/0.2.1/). The package was published on 2026-12-20. The Registry listing is still pending.

1. Both public artifacts include `<!-- mcp-name: io.github.Aryan-Arora/toksnip -->`. Preserve that capitalization during publisher authentication.
2. The [VS Code parser](https://github.com/microsoft/vscode/blob/efda38e70c05a91a89e6d8261990aa2463b935bd/src/vs/platform/mcp/common/mcpManagementService.ts#L148-L153) generated `uvx toksnip@0.2.1`. That command and the existing explicit entry point passed fresh PyPI checks. Claude Code connected in an isolated configuration.
3. The listing points to the [live setup guide](https://toksnip.vercel.app/start#start-mcp). Production does not serve the dedicated `/mcp` page yet. The official publisher 1.8.41 accepted this draft with `mcp-publisher validate`. Complete [GitHub authentication](https://modelcontextprotocol.io/registry/authentication), then [publish](https://modelcontextprotocol.io/registry/quickstart) and verify discovery and setup in a fresh client. Keep publisher credentials outside the repository.

Suggested listing copy follows.

> Count tokens and shorten prompts, repetitive logs and local files in Claude Code, Cursor or VS Code. Review edits and protected text before use. Toksnip returns the result to your MCP host, which controls what goes to the model.
