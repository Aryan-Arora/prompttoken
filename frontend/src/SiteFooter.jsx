import { OPERATOR_NAME, PRODUCT_NAME, REPOSITORY_URL } from "./brand.js";
import "./SiteFooter.css";

const footerGroups = [
  {
    title: "Product",
    links: [
      { href: "/analyze", label: "Analyze" },
      { href: "/compress", label: "Compress" },
      { href: "/log-compressor", label: "Log compressor" },
      { href: "/connect-logs", label: "Loki and Datadog" },
      { href: "/benchmarks", label: "Benchmarks" },
      { href: "/research", label: "Research" },
    ],
  },
  {
    title: "Resources",
    links: [
      { href: "/how-toksnip-helps", label: "What it helps with" },
      { href: "/start", label: "Get started" },
      { href: "/docs", label: "Documentation" },
      { href: "/mcp", label: "MCP setup" },
      { href: "/support", label: "Support" },
      { href: REPOSITORY_URL, label: "GitHub" },
    ],
  },
  {
    title: "Guides",
    links: [
      { href: "/claude-code-limit", label: "Claude Code limit" },
      { href: "/claude-code-compact", label: "Claude Code /compact" },
      { href: "/claude-code-codex-tokens", label: "Claude Code vs Codex tokens" },
      { href: "/prompt-is-too-long", label: "Prompt is too long" },
      { href: "/prompt-compression", label: "Prompt compression" },
    ],
  },
  {
    title: "Compare",
    links: [
      { href: "/rtk-vs-headroom", label: "RTK vs Headroom" },
      { href: "/llmlingua-vs-toksnip", label: "LLMLingua vs Toksnip" },
      { href: "/grep-vs-log-compression", label: "grep vs Toksnip" },
      { href: "/prompt-caching-vs-compression", label: "Caching vs compression" },
    ],
  },
  {
    title: "Legal",
    links: [
      { href: "/privacy", label: "Privacy" },
      { href: "/terms", label: "Terms" },
      { href: "/refunds", label: "Refunds" },
      { href: "/shipping", label: "Shipping" },
      { href: "/contact", label: "Contact" },
      { href: "/security", label: "Security" },
    ],
  },
];

export default function SiteFooter({ brand, desktop, navigate, path, feedback }) {
  const groups = desktop ? footerGroups.filter(({ title }) => !["Product", "Guides", "Compare"].includes(title)) : footerGroups;

  return (
    <footer className={desktop ? "site-footer site-footer--compact" : "site-footer"}>
      <div className="site-footer-layout site-width">
        {!desktop && (
          <div className="site-footer-identity">
            <a href="/" className="brand" onClick={navigate} aria-label={`${PRODUCT_NAME} home`}>{brand}</a>
            {OPERATOR_NAME && <p>Built by {OPERATOR_NAME}</p>}
          </div>
        )}
        <nav aria-label="Footer" className="site-footer-nav">
          {groups.map(({ title, links }) => (
            <div className="site-footer-group" key={title}>
              {!desktop && <h2>{title}</h2>}
              <ul aria-label={desktop ? title : undefined}>
                {links.filter(link => !desktop || link.href !== "/mcp").map(({ href, label }) => (
                  <li key={href}>
                    <a
                      className="site-footer-link"
                      href={href}
                      onClick={href.startsWith("/") ? navigate : undefined}
                      aria-current={path === href ? "page" : undefined}
                    >
                      {label}
                    </a>
                  </li>
                ))}
                {title === "Resources" && <li>{feedback}</li>}
              </ul>
            </div>
          ))}
        </nav>
      </div>
    </footer>
  );
}
