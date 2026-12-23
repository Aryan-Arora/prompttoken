import { useEffect, useState } from "react";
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

// Shown on the first visit to each page in this browser, then never again.
export default function FirstRunTip({ page }) {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const key = `toksnip.tip.${page}`;
    try {
      if (localStorage.getItem(key)) return;
      localStorage.setItem(key, "seen");
    } catch {
      return; // Without storage the tip would come back on every visit.
    }
    setOpen(true);
  }, [page]);

  if (!open) return null;
  return (
    <aside className="first-tip" aria-label="First time here">
      <dl>
        {TIPS[page].map(([title, text]) => <div key={title}><dt>{title}</dt><dd>{text}</dd></div>)}
      </dl>
      <button type="button" className="button button-secondary" onClick={() => setOpen(false)}>Got it</button>
    </aside>
  );
}
