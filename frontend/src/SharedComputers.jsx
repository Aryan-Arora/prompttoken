import { useCallback, useEffect, useState } from "react";
import { useAuth } from "./AuthContext.jsx";
import CopyButton from "./CopyButton.jsx";
import "./Activity.css";
import "./SharedComputers.css";

export const APPS = { "claude-code": "Claude Code", codex: "Codex", cursor: "Cursor", "mac-app": "Mac app", other: "Other tools" };
const number = value => Math.abs(value).toLocaleString();
const plural = (count, word) => `${count.toLocaleString()} ${word}${count === 1 ? "" : "s"}`;

// Savings from Toksnip running on the person's own computers. They arrive only if sharing was switched on
// there, and the computer reports them, so they stay apart from what the server counted.
export default function SharedComputers() {
  const { apiFetch } = useAuth();
  const [data, setData] = useState(null);
  const [link, setLink] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const request = useCallback(async (path, options, problem) => {
    const response = await apiFetch(path, options);
    if (!response.ok) throw new Error(problem);
    return response.status === 204 ? null : response.json();
  }, [apiFetch]);

  const load = useCallback(async () => {
    setData(await request("/account/shared-savings?days=30", {}, "Could not load your computers. Reload the page to try again."));
  }, [request]);

  useEffect(() => { load().catch(issue => setError(issue.message)); }, [load]);

  async function run(action) {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (issue) {
      setError(issue.message);
    } finally {
      setBusy(false);
    }
  }

  const getCode = () => run(async () => {
    setLink(await request("/account/shared-savings/code", { method: "POST" }, "Could not make a code. Try again."));
  });
  const check = () => run(async () => { await load(); });
  const disconnect = () => run(async () => {
    await request("/account/shared-savings", { method: "DELETE" }, "Could not disconnect. Try again.");
    setLink(null);
    await load();
  });

  const command = link && `uvx toksnip@latest share connect ${link.code}`;
  return (
    <section className="panel account-savings shared" aria-labelledby="computers-title">
      <div className="account-section-heading">
        <div>
          <h2 id="computers-title">On your computers</h2>
          <p>Claude Code, Codex, Cursor and the Mac app, over the last 30 days. Shown only if you switch sharing on and connect the computer.</p>
        </div>
        {data?.computers > 0 && <button className="button button-secondary" type="button" onClick={disconnect} disabled={busy}>Disconnect {data.computers === 1 ? "computer" : "all computers"}</button>}
      </div>
      {error && <p className="account-error" role="alert">{error}</p>}
      {data?.computers > 0 && (
        <>
          <p className="shared-total">
            <strong>{number(data.tokens_saved)}</strong> {data.tokens_saved < 0 ? "tokens added" : "tokens saved"} in {plural(data.runs, "run")} on {plural(data.computers, "connected computer")}
          </p>
          {data.by_app.length > 0 && (
            <dl className="shared-apps">
              {data.by_app.map(row => (
                <div key={row.app}>
                  <dt>{APPS[row.app]}</dt>
                  <dd>{number(row.tokens_saved)}{row.tokens_saved < 0 ? " added" : ""} <small>{plural(row.runs, "run")}</small></dd>
                </div>
              ))}
            </dl>
          )}
        </>
      )}
      {link ? (
        <div className="shared-link" role="status">
          <p>Run this on the computer within {link.minutes} minutes. It needs Toksnip 0.3.0 or later, and it asks before it switches sharing on.</p>
          <div><code>{command}</code><CopyButton text={command} /></div>
          <button className="button button-secondary" type="button" onClick={check} disabled={busy}>I ran it</button>
        </div>
      ) : data && (
        <button className="button button-secondary shared-start" type="button" onClick={getCode} disabled={busy}>Connect a computer</button>
      )}
      <p className="account-muted">The computer sends daily totals only: runs, tokens saved and which app. Never prompts, code or file names. Your computer reports these numbers, so they are not added to the ones above. Stop any time with <code>toksnip share off</code>.</p>
    </section>
  );
}
