import { useState } from "react";
import { useAuth } from "./AuthContext.jsx";
import { track } from "./analytics.js";

export default function SaveRunButton({ kind, originalText, result, title }) {
  const { configured, user, apiFetch } = useAuth();
  const [status, setStatus] = useState("");
  const [saving, setSaving] = useState(false);

  if (!configured) return null;

  if (!user) {
    return (
      <a className="button button-secondary save-run-button" href="/account">
        Sign in to save
      </a>
    );
  }

  async function save() {
    setSaving(true);
    setStatus("");
    try {
      const response = await apiFetch("/account/runs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ kind, original_text: originalText, result, title }),
      });
      if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        throw new Error(body.detail || "Could not save this result.");
      }
      track("save_run", { kind });
      setStatus("Saved to your account");
    } catch (error) {
      setStatus(error.message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="save-run-control">
      <button className="button button-secondary save-run-button" type="button" onClick={save} disabled={saving || status === "Saved to your account"}>
        {saving ? "Saving…" : status === "Saved to your account" ? "Saved" : "Save to account"}
      </button>
      {status && <span role="status">{status}</span>}
    </div>
  );
}
