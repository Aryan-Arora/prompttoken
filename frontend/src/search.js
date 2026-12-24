// Only stable public paths belong here. Never derive search data from the
// current URL, prompt, auth state, saved runs or query string.
export const origin = "https://toksnip.com";
export const pages = {
  "/": [
    "Prompt & Log Compression for Developers | Toksnip",
    "Cut input tokens before sending prompts, logs or documents to an LLM. See every edit, protect instructions and compare token savings in Toksnip.",
  ],
  "/claude-code-limit": [
    "Claude Code Usage Limit: How to Make It Last | Toksnip",
    "See what fills a Claude Code usage limit, shorten long logs and files before Claude reads them, and compare measured token counts for ten files.",
  ],
  "/log-compressor": [
    "Log Compressor for LLMs | Compare Server Logs | Toksnip",
    "Inspect a 56-line server log before and after compression. Find a slow query and payment error, check the token savings and try the example in the editor.",
  ],
  "/mcp": [
    "Local MCP Server for Claude Code, Cursor and VS Code | Toksnip",
    "Configure local file and prompt compression with uvx or pip. Copy the setup for your MCP host, verify the connection and review what leaves your computer.",
  ],
  "/download": [
    "Toksnip Mac App: Shorten Selected Text | Toksnip",
    "Download the Toksnip Mac app for Apple Silicon Macs. Shorten selected text with a shortcut, preview the change and copy or replace it.",
  ],
  "/api-docs": [
    "Toksnip API Guide: Compress Text over HTTP | Toksnip",
    "Send text to the Toksnip compress endpoint with an API key. Read the request fields, protected spans, prompt-cache prefix, responses and errors.",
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
    "LLM Token Counter & Prompt Analyzer | Toksnip",
    "Compare token counts across tokenizers, inspect how your prompt splits into tokens and find redundant wording before calling a language model.",
  ],
  "/benchmarks": [
    "Prompt Compression Benchmarks | Toksnip",
    "Compare token savings with uncompressed baselines, answer quality and confidence intervals. Explore where compression works and where it hurts.",
  ],
  "/start": [
    "Get Started: Stretch Your Claude Code Limit | Toksnip",
    "Make your Claude Code limit last longer. Try a prompt or server log in the browser, then install the Toksnip MCP server in Claude Code or Cursor to preview edits before using them.",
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

const shareImage = origin + "/toksnip-share.png";

export function metadata(path) {
  const page = Object.hasOwn(pages, path) && pages[path];
  if (!page) {
    return {
      title: path === "/account" ? "Account | Toksnip" : "Page not found | Toksnip",
      meta: { robots: "noindex" },
    };
  }
  const [title, description] = page;
  const canonical = origin + path;
  const imageAlt = "Toksnip. Compress prompts. Cut token costs.";
  const website = { "@type": "WebSite", "@id": origin + "/#website", name: "Toksnip", url: origin + "/" };
  const graph = [website, {
    "@type": path === "/docs" ? "TechArticle" : "WebPage",
    "@id": canonical + "#page", url: canonical, name: title, description,
    inLanguage: "en", isPartOf: { "@id": website["@id"] },
  }];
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
