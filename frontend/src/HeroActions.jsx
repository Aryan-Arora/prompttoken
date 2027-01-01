import { useEffect, useRef, useState } from "react";
import { AGENT_PROMPT } from "./brand.js";
import "./HeroActions.css";

function useCopied() {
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
  return [state, copy];
}

const Mark = ({ done }) => (
  <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {done ? <path d="m5 12.5 4.5 4.5L19 7" /> : <><rect x="8" y="8" width="11.5" height="11.5" rx="2.5" /><path d="M16 8V6.5A2.5 2.5 0 0 0 13.5 4h-7A2.5 2.5 0 0 0 4 6.5v7A2.5 2.5 0 0 0 6.5 16H8" /></>}
  </svg>
);

const Editor = ({ navigate, children }) => <a className="hero-editor" href="/compress" onClick={navigate}>{children}</a>;

// A ticket whose stub tears off when the line is copied.
function Ticket({ navigate }) {
  const [state, copy] = useCopied();
  const copied = state === "copied";
  return (
    <div className="hero-ticket-row">
      <button type="button" className="hero-ticket" title={AGENT_PROMPT} data-state={state} onClick={copy}>
        <span className="ticket-body" aria-live="polite">
          <strong>{copied ? "Copied. Now paste it" : "Set up with your agent"}</strong>
          <span>{state === "blocked" ? AGENT_PROMPT : copied ? "In Claude Code, Codex or Cursor" : "For Claude Code, Codex and Cursor"}</span>
        </span>
        <span className="ticket-stub" aria-hidden="true">Copy</span>
      </button>
      <Editor navigate={navigate}>Or paste text in the editor</Editor>
    </div>
  );
}

// The line, already typed into an agent's message box.
function Composer({ navigate }) {
  const [state, copy] = useCopied();
  return (
    <div className="hero-composer-row">
      <button type="button" className="hero-composer" data-state={state} onClick={copy}>
        <span className="composer-line"><span>{AGENT_PROMPT}</span></span>
        <span className="composer-foot">
          <span aria-live="polite">{state === "copied" ? "Copied. Paste it to your agent." : "Send this to Claude Code, Codex or Cursor"}</span>
          <span className="composer-send"><Mark done={state === "copied"} /><span>{state === "copied" ? "Copied" : "Copy"}</span></span>
        </span>
      </button>
      <Editor navigate={navigate}>Or paste text in the editor</Editor>
    </div>
  );
}

// Two ways in, by how the visitor already works.
function Doors({ navigate }) {
  const [state, copy] = useCopied();
  return (
    <div className="hero-doors">
      <button type="button" onClick={copy} data-state={state}>
        <span>I use <b>Claude Code, Codex or Cursor</b></span>
        <em aria-live="polite">{state === "copied" ? "Copied, now paste it" : "Copy the setup line"}</em>
      </button>
      <a href="/compress" onClick={navigate}>
        <span>I paste into <b>ChatGPT, Claude or Gemini</b></span>
        <em>Open the editor</em>
      </a>
    </div>
  );
}

const variants = { ticket: Ticket, message: Composer, doors: Doors };
export default function HeroActions({ navigate }) {
  const [name, setName] = useState("ticket");
  useEffect(() => setName(new URLSearchParams(location.search).get("hero") || "ticket"), []);
  const Variant = variants[name] ?? Ticket;
  return <Variant navigate={navigate} />;
}
