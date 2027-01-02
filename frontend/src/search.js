// Each entry is [title, description]. The build fails if a title is over 60
// characters or a description is not 70 to 160, which search results cut off.
// Only stable public paths belong here. Never derive search data from the
// current URL, prompt, auth state, saved runs or query string.
export const origin = "https://toksnip.com";
export const pages = {
  "/": [
    "Make AI Limits Last Longer: Prompt Compression | Toksnip",
    "Shorten prompts, logs and documents before you send them to ChatGPT, Claude, Gemini or any AI model. See every edit and compare token counts.",
  ],
  "/claude-code-limit": [
    "Claude Code Usage Limit: How to Make It Last | Toksnip",
    "See what fills a Claude Code usage limit, shorten long logs and files before Claude reads them, and compare measured token counts for ten files.",
  ],
  "/prompt-is-too-long": [
    "“Prompt Is Too Long” in Claude: How to Fix It | Toksnip",
    "Fix “Prompt is too long” in Claude Code with /compact, /clear or /rewind, and shorten a log or document that does not fit in Claude or ChatGPT.",
  ],
  "/claude-code-compact": [
    "Claude Code /compact: What It Keeps and Forgets | Toksnip",
    "What /compact keeps and forgets in Claude Code, when auto-compact runs, how to change it with /autocompact, and when /clear or /rewind is better.",
  ],
  "/claude-code-codex-tokens": [
    "Claude Code vs Codex Token Usage: How Each Works | Toksnip",
    "How Claude Code and Codex cache, summarise and cut text, why short questions use many tokens, and how much of a long log reaches the model.",
  ],
  "/prompt-compression": [
    "Prompt Compression: Methods, Results and Risks | Toksnip",
    "How prompt compression works, how it affected answers in a test of 271 prompts, and which text is worth shortening: logs, documents or instructions.",
  ],
  "/rtk-vs-headroom": [
    "RTK vs Headroom vs Toksnip: Tested on the Same Logs",
    "Compare RTK, Headroom and Toksnip: what each one shortens, Headroom and Toksnip results on eight public logs, and outside tests of the effect on cost.",
  ],
  "/llmlingua-vs-toksnip": [
    "LLMLingua vs Toksnip: Which Prompt Compressor? | Toksnip",
    "Compare LLMLingua-2 and Toksnip on prompts, documents and eight public logs, and see which text each one suits. Toksnip itself uses LLMLingua-2.",
  ],
  "/grep-vs-log-compression": [
    "Shorten Logs for Claude: grep vs tail vs Toksnip",
    "How to shorten a log for Claude or ChatGPT. Compare grep, tail and Toksnip on eight public logs: tokens left, errors kept and whether the cause survives.",
  ],
  "/prompt-caching-vs-compression": [
    "Prompt Caching vs Prompt Compression: Which Saves More?",
    "Prompt caching makes repeated text cheaper, and compression makes new text shorter. See when to use each, what breaks the cache, and a worked example.",
  ],
  "/how-toksnip-helps": [
    "What Toksnip Helps You Do With Long Logs and Documents",
    "See how Toksnip helps with long logs, usage limits, documents and AI apps: what you do, what you get, and when another tool is the better choice.",
  ],
  "/log-compressor": [
    "Log Compressor for LLMs | Compare Server Logs | Toksnip",
    "Inspect a 56-line server log before and after compression. Find a slow query and payment error, check the token savings and try the example in the editor.",
  ],
  "/connect-logs": [
    "Loki and Datadog Logs in Claude With Fewer Tokens | Toksnip",
    "Fetch Grafana Loki or Datadog logs from your terminal or Claude Code, group the repeated lines and check that every distinct warning and error is still there.",
  ],
  "/mcp": [
    "Local MCP Server for Claude Code, Cursor, VS Code | Toksnip",
    "Configure local file and prompt compression with uvx or pip. Copy the setup for your MCP host, verify the connection and review what leaves your computer.",
  ],
  "/research": [
    "Prompt, Log and MCP Compression Results | Toksnip Research",
    "Compare LogHub savings, IFEval instruction following and MCP file-reading costs. Download aggregate data with source code, baselines and limitations.",
  ],
  "/compress": [
    "Free AI Prompt & Log Compressor | Toksnip",
    "Shorten prompts, collapse repetitive server logs and trim documents around a question. Protect exact text and review the before-and-after diff.",
  ],
  "/analyze": [
    "Free Token Counter: GPT, Llama, Qwen, Mistral | Toksnip",
    "Count the tokens in a prompt, log or document with several tokenizers at once. See where the text splits and which wording you could cut.",
  ],
  "/benchmarks": [
    "Prompt Compression Benchmarks | Toksnip",
    "Compare token savings with uncompressed baselines, answer quality and confidence intervals. Explore where compression works and where it hurts.",
  ],
  "/start": [
    "Get Started: Stretch Your Claude Code Limit | Toksnip",
    "Make your Claude Code limit last longer. Try a prompt or server log in the browser, then install the Toksnip MCP server in Claude Code or Cursor.",
  ],
  "/docs": [
    "Prompt Compression API & MCP Documentation | Toksnip",
    "Count tokens, compress prompts and protect text with Toksnip. Find REST API examples, Python setup, local installation and MCP client instructions.",
  ],
  "/support": [
    "Setup Help & Troubleshooting | Toksnip",
    "Troubleshoot tokenizers, compression and local setup. Find out how to report a bug without sending sensitive prompts or logs.",
  ],
  "/security": [
    "Account, API Key & Prompt Security | Toksnip",
    "Learn how Toksnip handles prompts, accounts, API keys and payments, and how to report a security issue privately.",
  ],
  "/privacy": [
    "Privacy Notice | Toksnip",
    "Read how Toksnip processes prompt text, handles storage and retention, and responds to privacy requests.",
  ],
  "/terms": [
    "Terms and Conditions | Toksnip",
    "Read the terms for using Toksnip and buying a paid plan, including billing, renewal, acceptable use, liability and governing law.",
  ],
  "/refunds": [
    "Cancellation & Refund Policy | Toksnip",
    "Cancel a Toksnip plan any time. Full refund within 7 days of a first payment or for charges in error, paid back in 5–7 business days.",
  ],
  "/shipping": [
    "Shipping & Delivery Policy | Toksnip",
    "Toksnip is a digital service with nothing shipped. A paid plan is applied to your account automatically after payment, usually within a minute.",
  ],
  "/contact": [
    "Contact Us | Toksnip",
    "Contact Toksnip about billing, cancellations, refunds, privacy requests, security reports and setup help.",
  ],
};

// Guides quote facts that change. Update the date when the page has been checked again.
// It is shown on the page, in the article data and in the sitemap.
export const GUIDE_DATES = {
  "/claude-code-compact": "2026-12-27",
  "/claude-code-codex-tokens": "2027-01-02",
  "/prompt-is-too-long": "2026-12-27",
  "/prompt-compression": "2026-12-27",
  "/rtk-vs-headroom": "2026-12-27",
  "/llmlingua-vs-toksnip": "2027-01-02",
  "/grep-vs-log-compression": "2027-01-02",
  "/prompt-caching-vs-compression": "2027-01-02",
  "/how-toksnip-helps": "2027-01-02",
};

// Kept out of search results and the sitemap. The descriptions are for link previews and site audits.
const unlisted = {
  "/account": [
    "Account | Toksnip",
    "Sign in to Toksnip to create and manage API keys, see how many tokens you have saved, and reopen your saved results.",
  ],
  "/profile": [
    "Profile | Toksnip",
    "Sign in to Toksnip to see your profile, change your name or password, check your plan, or delete your account.",
  ],
  "/owner": [
    "Owner | Toksnip",
    "Private page for the owner of Toksnip. The numbers here load only for the owner's signed-in account.",
  ],
};
const notFound = [
  "Page not found | Toksnip",
  "This Toksnip page does not exist or has moved. Go to the home page to shorten prompts, logs and documents.",
];

const shareImage = origin + "/toksnip-share.png";

export function metadata(path) {
  const page = Object.hasOwn(pages, path) && pages[path];
  if (!page) {
    const [title, description] = Object.hasOwn(unlisted, path) ? unlisted[path] : notFound;
    return { title, meta: { description, robots: "noindex" } };
  }
  const [title, description] = page;
  const canonical = origin + path;
  const imageAlt = "Toksnip. Make your AI limits last longer.";
  const publisher = {
    "@type": "Organization", "@id": origin + "/#organization", name: "Toksnip", url: origin + "/", logo: origin + "/mark.svg",
    sameAs: ["https://github.com/Aryan-Arora/prompttoken", "https://pypi.org/project/toksnip/"],
  };
  const website = { "@type": "WebSite", "@id": origin + "/#website", name: "Toksnip", url: origin + "/", publisher: { "@id": publisher["@id"] } };
  const checked = GUIDE_DATES[path];
  const graph = [website, {
    "@type": checked || path === "/docs" ? "TechArticle" : "WebPage",
    "@id": canonical + "#page", url: canonical, name: title, description,
    inLanguage: "en", isPartOf: { "@id": website["@id"] },
    ...(checked && { headline: title.split(" | ")[0], dateModified: checked, author: { "@id": publisher["@id"] }, publisher: { "@id": publisher["@id"] } }),
  }, publisher];
  if (path === "/research") {
    const id = canonical + "#measurements";
    graph[1].mainEntity = { "@id": id };
    graph.push({
      "@type": "Dataset", "@id": id, name: title, description, url: canonical,
      variableMeasured: ["Input tokens saved", "Instructions followed", "Conversation tokens"],
      distribution: { "@type": "DataDownload", contentUrl: origin + "/measurements.json", encodingFormat: "application/json" },
    });
  }
  if (path === "/") {
    graph.push({
      "@type": "WebApplication", "@id": origin + "/#app", name: "Toksnip",
      url: canonical, image: shareImage, description, applicationCategory: "DeveloperApplication",
      operatingSystem: "Web", sameAs: "https://github.com/Aryan-Arora/prompttoken", featureList: ["Token counting", "Prompt compression", "Log compression", "Protected text"],
    });
  }
  return {
    title, canonical, schema: { "@context": "https://schema.org", "@graph": graph },
    meta: {
      description, robots: "index,follow,max-image-preview:large",
      "og:type": "website", "og:site_name": "Toksnip", "og:url": canonical,
      "og:title": title, "og:description": description, "og:image": shareImage,
      "og:image:width": "1200", "og:image:height": "630", "og:image:alt": imageAlt,
      "twitter:card": "summary_large_image", "twitter:title": title,
      "twitter:description": description, "twitter:image": shareImage, "twitter:image:alt": imageAlt,
    },
  };
}

// React 19 hoists title/meta/link. Keep the JSON-LD in sync on SPA navigation.
export function schemaText(schema) {
  return JSON.stringify(schema).replaceAll("<", "\\u003c");
}
