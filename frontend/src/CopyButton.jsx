import { useEffect, useState } from "react";

export default function CopyButton({ text }) {
  const [status, setStatus] = useState("Copy");
  useEffect(() => {
    if (status === "Copy") return;
    const timer = setTimeout(() => setStatus("Copy"), 2400);
    return () => clearTimeout(timer);
  }, [status]);

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setStatus("Copied");
    } catch {
      setStatus("Select text to copy");
    }
  }

  return (
    <button type="button" className="copy-button" onClick={copy} aria-live="polite">
      <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.65" aria-hidden="true">
        {status === "Copied" ? <path d="m5 12 4 4L19 6" /> : (
          <>
            <rect x="8" y="8" width="11" height="11" rx="2"/>
            <path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2"/>
          </>
        )}
      </svg>
      {status}
    </button>
  );
}
