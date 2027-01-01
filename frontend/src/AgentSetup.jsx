import { useEffect, useRef, useState } from "react";
import { AGENT_PROMPT } from "./brand.js";
import "./AgentSetup.css";

// A ticket that copies the line to paste into an AI agent. Its stub tears off, then comes back.
export default function AgentSetup({ children }) {
  const [state, setState] = useState("idle");
  const timer = useRef(null);
  useEffect(() => () => clearTimeout(timer.current), []);

  async function copy() {
    clearTimeout(timer.current);
    try {
      await navigator.clipboard.writeText(AGENT_PROMPT);
      setState("copied");
      timer.current = setTimeout(() => setState("idle"), 6000);
    } catch {
      setState("blocked");
    }
  }

  const [title, note] = {
    idle: ["Set up with your agent", "For Claude Code, Codex and Cursor"],
    copied: ["Copied. Now paste it", "In Claude Code, Codex or Cursor"],
    blocked: ["Copy the line below", "Your browser blocked the button"],
  }[state];

  return (
    <div className="agent-setup">
      <button type="button" className="ticket" title={AGENT_PROMPT} data-state={state} onClick={copy}>
        <span className="ticket-body" role="status">
          <strong>{title}</strong>
          <span>{note}</span>
        </span>
        <span className="ticket-stub" aria-hidden="true">Copy</span>
      </button>
      {children}
      {state === "blocked" && <code className="ticket-line">{AGENT_PROMPT}</code>}
    </div>
  );
}
