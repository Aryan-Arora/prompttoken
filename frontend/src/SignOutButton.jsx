import { useState } from "react";
import { useAuth } from "./AuthContext.jsx";

export default function SignOutButton({ children = "Sign out", disabled }) {
  const { signOut } = useAuth();
  const [status, setStatus] = useState("");

  async function leave() {
    setStatus("pending");
    try {
      await signOut();
    } catch {
      setStatus("failed");
    }
  }

  return (
    <>
      <button className="button button-secondary" type="button" disabled={disabled || status === "pending"} onClick={leave}>
        {status === "pending" ? "Signing out…" : children}
      </button>
      {status === "failed" && <p role="alert" className="account-error">Could not confirm sign-out. Check your connection and try again.</p>}
    </>
  );
}
