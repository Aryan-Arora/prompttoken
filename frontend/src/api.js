export const DESKTOP_BUILD = import.meta.env.VITE_TOKSNIP_DESKTOP === "1";
export const API_URL = (import.meta.env.VITE_API_URL || (import.meta.env.DEV && !DESKTOP_BUILD ? "http://localhost:8000" : "/api")).replace(/\/$/, "");
export const DEFAULT_TOKENIZERS = ["gpt-4o", DESKTOP_BUILD ? "gpt-3.5-4" : "llama"];
export const MODEL_METHODS_AVAILABLE = import.meta.env.VITE_MODEL_METHODS === "1" || (import.meta.env.DEV && !DESKTOP_BUILD);
// Where this build runs, for notes about methods it leaves out. The Mac app ships without the AI model libraries.
export const THIS_BUILD = DESKTOP_BUILD ? "this app" : "this site";

// Turn a failed request into a sentence a person can act on. `status` is the HTTP status if the server
// answered; a TypeError from fetch means it never got an answer.
export function friendlyError(issue, status) {
  const offline = typeof navigator !== "undefined" && navigator.onLine === false;
  if (offline) return "You're offline. Connect to the internet and try again.";
  if (issue instanceof TypeError) {
    return import.meta.env.DEV || DESKTOP_BUILD
      ? "Can't reach the Toksnip engine. If you started it yourself, check that the backend is running."
      : "Can't reach Toksnip right now. Check your connection and try again in a moment.";
  }
  if (status === 429) return "Too many requests in a short time. Wait a minute and try again.";
  if (status === 413) return "That text is too large to send. Try a shorter piece.";
  if (status === 504) return issue?.message || "This took too long. Try a shorter text.";
  if (status === 503 && /not on this computer/.test(issue?.message || "")) {
    return "A tokenizer's word list isn't on this computer and couldn't be downloaded (are you offline?). "
      + "Choose GPT-4o, which works offline, or connect once so it can download.";
  }
  if (status >= 500) return "Something went wrong on our side. Try again in a moment.";
  return issue?.message || "Something went wrong. Try again.";
}

// The server's own sentence for a failed request, or `fallback` if it did not send one.
export async function readError(response, fallback) {
  const body = await response.json().catch(() => ({}));
  return typeof body?.detail === "string" ? body.detail : fallback;
}

// Both the feedback form and the early access form store their message here (backend/app/feedback.py).
export async function sendFeedback(message, token) {
  const response = await fetch(`${API_URL}/feedback`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: JSON.stringify(message),
  });
  if (!response.ok) throw Object.assign(new Error(await readError(response, "")), { status: response.status });
}

// Short name for a tokenizer label, e.g. "Llama-style comparison (TinyLlama 1.1B)" -> "Llama-style comparison".
export function shortTokenizerName(label) {
  return (label || "").replace(/\s*\(.*\)\s*$/, "");
}
