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
| Fix “Prompt is too long” | /prompt-is-too-long | Follow the steps, then compare with Anthropic's error reference |
| Decide between /compact and /clear | /claude-code-compact | Check each claim against the linked Claude Code pages |
| Understand token use in Claude Code and Codex | /claude-code-codex-tokens | Rerun `backend/scripts/agent_output_cut.py` and open the linked Codex source |
| Learn what prompt compression does | /prompt-compression | See the measured loss as well as the savings |
| Choose between RTK, Headroom and Toksnip | /rtk-vs-headroom | Rerun `backend/scripts/compare_headroom.py` |
| Choose between LLMLingua and Toksnip | /llmlingua-vs-toksnip | Rerun `backend/scripts/compare_llmlingua.py` |
| Shorten a log for a model with grep, tail or Toksnip | /grep-vs-log-compression | Rerun `backend/scripts/compare_log_cuts.py` |
| Decide between prompt caching and compression | /prompt-caching-vs-compression | Check the arithmetic against the providers' linked prices |
| See whether Toksnip fits a situation | /how-toksnip-helps | Follow the links to each measurement, and read when not to use it |
| Build an integration | /docs#api | See the request fields and approval boundary |

The original HTML is the source of truth. The optional [plain-text directory](../../frontend/public/llms.txt) helps readers find the same URLs. It grants no permissions or ranking guarantees. [Google's AI search guidance](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide) emphasizes useful, crawlable pages and original information.

## Before launch

On 2026-12-20, a small public web search found the [SDK package](https://pypi.org/project/toksnip-sdk/) for both “Toksnip MCP server for Claude Code” and “Toksnip prompt compression benchmarks”. The returned results did not include the Toksnip site for either query. Three checks without the brand about compressing logs, measuring instruction following and reducing file tokens in Cursor surfaced no Toksnip results. These observations cover a single search sample. They cannot establish keyword demand, search rank or AI citation rates.

The existing production host still returned HTML for robots.txt and sitemap.xml on that date. After release, run the following commands from the repository root.

```sh
cd frontend
node scripts/measurements.mjs
node scripts/check-seo.mjs https://toksnip.com
```

Verify public URLs using Google Search Console and Bing Webmaster Tools. Review actual crawler requests and any WAF blocks against provider guidance. [OAI-SearchBot](https://developers.openai.com/api/docs/bots) and [Claude-SearchBot](https://support.claude.com/en/articles/8896518-does-anthropic-crawl-data-from-the-web-and-how-can-site-owners-block-the-crawler) serve search purposes. Treat training access separately. Do not grant privileged access based on a user-agent string. Preview pages are intentionally protected.

The guides and comparisons quote facts that change, such as Claude Code commands and other tools' versions. Check them monthly and after large Claude Code releases, then update `GUIDE_DATES` in `frontend/src/search.js`. After a page changes, tell Bing and the other IndexNow engines; the key file is in `frontend/public`. Google does not use IndexNow.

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

The [official MCP Registry entry](https://registry.modelcontextprotocol.io/?q=toksnip) was published on 2026-12-20. The [0.2.1 public record](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.Aryan-Arora%2Ftoksnip/versions/0.2.1) matched [server.json](server.json). A fresh install from PyPI using the published identifier and version connected in Claude Code.

For future releases, keep the exact ownership marker `<!-- mcp-name: io.github.Aryan-Arora/toksnip -->` in the PyPI description. Update the server and package versions together and check the [setup guide](https://toksnip.com/start#start-mcp). Validate the manifest with `mcp-publisher validate docs/discovery/server.json`. From 0.3.0 the `registry` job in `.github/workflows/publish.yml` publishes it on each GitHub release, after the PyPI upload, using GitHub OIDC; by hand, see the [quickstart](https://modelcontextprotocol.io/registry/quickstart). Keep credentials outside the repository. Verify search, the latest version and a clean installation after publication.

Suggested listing copy follows.

> Count tokens and shorten prompts, repetitive logs and local files in Claude Code, Cursor or VS Code. Review edits and protected text before use. Toksnip returns the result to your MCP host, which controls what goes to the model.
