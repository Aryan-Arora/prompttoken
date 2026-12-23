import { useState } from "react";
import { API_URL, friendlyError } from "./api.js";
import "./EarlyAccess.css";

const PLANS = ["Pro", "Team"];

// Stored with the feedback messages (backend/app/feedback.py), so it needs no table of its own.
// The site owner reads the list with GET /feedback; every entry starts with "Early access:".
export default function EarlyAccess({ plan, setPlan }) {
  const [email, setEmail] = useState("");
  const [state, setState] = useState("idle");
  const [error, setError] = useState("");

  async function submit(event) {
    event.preventDefault();
    if (state === "sending") return;
    setState("sending");
    setError("");
    try {
      const response = await fetch(`${API_URL}/feedback`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ kind: "other", page: "home", message: `Early access: ${plan}`, contact: email.trim() }),
      });
      if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        throw Object.assign(new Error(typeof body.detail === "string" ? body.detail : ""), { status: response.status });
      }
      setState("sent");
    } catch (issue) {
      setError(friendlyError(issue, issue.status));
      setState("idle");
    }
  }

  return (
    <div id="early-access" className="early-access">
      <div>
        <h3>Pro and Team are coming soon.</h3>
        <p>Leave your email and we’ll write once, when your plan opens. We store the address and the plan you pick, and use them for nothing else.</p>
      </div>
      {state === "sent" ? (
        <p className="early-access-done" role="status"><strong>You’re on the {plan} list.</strong> We’ll write to {email.trim()} when it opens.</p>
      ) : (
        <form onSubmit={submit}>
          <div className="early-access-plans" role="group" aria-label="Plan">
            {PLANS.map((name) => (
              <button key={name} type="button" aria-pressed={plan === name} onClick={() => setPlan(name)}>{name}</button>
            ))}
          </div>
          <label htmlFor="early-access-email">Email</label>
          <div className="early-access-row">
            <input id="early-access-email" type="email" required maxLength={200} autoComplete="email" value={email}
              onChange={(event) => setEmail(event.target.value)} />
            <button className="button button-primary" type="submit" disabled={state === "sending"}>
              {state === "sending" ? "Sending…" : "Tell me when it opens"}
            </button>
          </div>
          {error && <p className="early-access-error" role="alert">{error}</p>}
        </form>
      )}
    </div>
  );
}
