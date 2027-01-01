import { useState } from "react";
import { AGENT_PROMPT } from "./brand.js";
import CopyButton from "./CopyButton.jsx";
import "./AgentSetup.css";

// The line on its paper slip. /start shows it as it is; the home page prints it on request.
export function AgentSlip({ title = "Paste this into Claude Code, Codex or Cursor", children }) {
  return (
    <div className="agent-slip">
      <div className="agent-slip-paper">
        <p>{title}</p>
        <code>{AGENT_PROMPT}</code>
        {children ?? <CopyButton text={AGENT_PROMPT} />}
      </div>
    </div>
  );
}

// One button. It copies the line, then prints it underneath so people see what they are about to paste.
export default function AgentSetup({ navigate }) {
  const [print, setPrint] = useState({ count: 0, copied: false });

  async function copy() {
    let copied = true;
    try {
      await navigator.clipboard.writeText(AGENT_PROMPT);
    } catch {
      copied = false;
    }
    setPrint(({ count }) => ({ count: count + 1, copied }));
  }

  return (
    <>
      <button type="button" className="button button-secondary" onClick={copy}>Set up with your agent</button>
      <div className="agent-print" role="status">
        <div key={print.count} hidden={!print.count}>
          <AgentSlip title={print.copied ? "Copied. Paste it into Claude Code, Codex or Cursor." : "Copy this line into Claude Code, Codex or Cursor."}>
            <a href="/mcp" onClick={navigate}>Set it up yourself</a>
          </AgentSlip>
        </div>
      </div>
    </>
  );
}
