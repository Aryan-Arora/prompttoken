import { useEffect, useRef, useState } from "react";
import { API_URL, DESKTOP_BUILD, friendlyError } from "./api.js";
import { useAuth } from "./AuthContext.jsx";
import "./Feedback.css";

const KINDS = [
  ["bug", "Something broke"],
  ["idea", "Idea"],
  ["praise", "Something I liked"],
  ["other", "Other"],
];

function pageName(path) {
  const name = (path || "/").replace(/^\//, "") || "home";
  return ["home", "analyze", "compress", "benchmarks", "docs", "account"].includes(name) ? name : "other";
}

// "Send feedback": a short message to the owner. Only what is typed here is sent (see
// backend/app/feedback.py); prompts on the page are not attached.
export default function Feedback({ path }) {
  const { optionalToken } = useAuth();
  const dialogRef = useRef(null);
  const [kind, setKind] = useState("bug");
  const [message, setMessage] = useState("");
  const [contact, setContact] = useState("");
  const [state, setState] = useState({ sending: false, sent: false, error: "" });

  useEffect(() => {
    const open = () => dialogRef.current?.showModal();
    window.addEventListener("toksnip:feedback", open);
    return () => window.removeEventListener("toksnip:feedback", open);
  }, []);

  if (DESKTOP_BUILD) return null;

  const close = () => {
    dialogRef.current?.close();
    if (state.sent) {
      setMessage("");
      setContact("");
      setState({ sending: false, sent: false, error: "" });
    }
  };

  const send = async (event) => {
    event.preventDefault();
    if (!message.trim() || state.sending) return;
    setState({ sending: true, sent: false, error: "" });
    try {
      const token = await optionalToken();
      const response = await fetch(`${API_URL}/feedback`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
        body: JSON.stringify({ kind, page: pageName(path), message, contact: contact || null }),
      });
      if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        throw Object.assign(new Error(typeof body.detail === "string" ? body.detail : ""), { status: response.status });
      }
      setState({ sending: false, sent: true, error: "" });
    } catch (failure) {
      setState({ sending: false, sent: false, error: friendlyError(failure, failure.status) });
    }
  };

  return (
    <>
      <button type="button" className="site-footer-link feedback-launcher" onClick={() => dialogRef.current?.showModal()}>
        Feedback
      </button>
      <dialog ref={dialogRef} className="feedback-dialog" aria-labelledby="feedback-title" onClose={close}>
        {state.sent ? (
          <div className="feedback-body">
            <h2 id="feedback-title">Thank you</h2>
            <p>Your message reached the person building Toksnip. {contact ? "They may reply to the contact you left." : ""}</p>
            <div className="feedback-actions">
              <button type="button" className="button button-primary" onClick={close}>Close</button>
            </div>
          </div>
        ) : (
          <form className="feedback-body" onSubmit={send}>
            <h2 id="feedback-title">Send feedback</h2>
            <p className="feedback-help">What broke, what was confusing, what you wish it did. Only what you type here is sent; your prompt is not attached.</p>
            <fieldset className="feedback-kinds">
              <legend>About</legend>
              {KINDS.map(([value, label]) => (
                <label key={value}>
                  <input type="radio" name="feedback-kind" value={value} checked={kind === value} onChange={() => setKind(value)} />
                  {label}
                </label>
              ))}
            </fieldset>
            <label htmlFor="feedback-message">Message</label>
            <textarea id="feedback-message" rows={5} maxLength={2000} required value={message}
              onChange={(event) => setMessage(event.target.value)} />
            <label htmlFor="feedback-contact">Email or handle, if you'd like a reply (optional)</label>
            <input id="feedback-contact" type="text" maxLength={200} value={contact} autoComplete="email"
              onChange={(event) => setContact(event.target.value)} />
            {state.error && <p className="feedback-error" role="alert">{state.error}</p>}
            <div className="feedback-actions">
              <button type="button" className="button button-secondary" onClick={close}>Cancel</button>
              <button type="submit" className="button button-primary" disabled={state.sending || !message.trim()}>
                {state.sending ? "Sending…" : "Send"}
              </button>
            </div>
          </form>
        )}
      </dialog>
    </>
  );
}
