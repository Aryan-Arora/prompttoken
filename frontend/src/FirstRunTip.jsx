import "./FirstRunTip.css";

const TIPS = {
  compress: [
    ["Protect exact text", "Highlight an ID, a quote or a rule and choose Protect selection. Those characters are copied exactly."],
    ["Read the risk check", "It flags removed names, numbers and words like “not”. It matches patterns and can miss a change in meaning, so read the Changes panel too."],
  ],
  analyze: [
    ["Counting changes nothing", "Analyze splits your text into tokens and points out wording that may be unnecessary. Your prompt stays as it is."],
    ["When you shorten it", "Compress opens with the same text. There you can protect passages that must stay exact, and a risk check flags removed names, numbers and words like “not”."],
  ],
};

// Closed until someone asks, so the tool itself is the first thing on the page.
export default function FirstRunTip({ page }) {
  return (
    <details className="first-tip">
      <summary>{page === "compress" ? "Tips: protect text and check the result" : "Tips: what counting does"}</summary>
      <dl>
        {TIPS[page].map(([title, text]) => <div key={title}><dt>{title}</dt><dd>{text}</dd></div>)}
      </dl>
    </details>
  );
}
