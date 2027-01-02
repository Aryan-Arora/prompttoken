import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { auth, authConfigured } from "./auth.js";
import { API_URL } from "./api.js";
import { loadDashboard } from "./dashboard.js";
import { resetPage } from "./resetLink.js";

const AuthContext = createContext(null);

function authMessage(result, fallback) {
  return result?.error?.message || result?.error?.code || fallback;
}

export function AuthProvider({ children }) {
  const [session, setSession] = useState(null);
  const [loading, setLoading] = useState(authConfigured);
  // The server turned this session's token down. One message then replaces the same error in every panel.
  const [refused, setRefused] = useState(false);

  const opening = useRef(null);
  const channel = useRef(null);
  const [workspace, setWorkspace] = useState(0);

  // Remount the editors too. A hidden Analyze panel, protected spans and a
  // pending file read must never carry the previous user's work across logout.
  const clearWorkspace = useCallback(() => {
    opening.current = null;
    setSession(null);
    setRefused(false);
    setWorkspace(id => id + 1);
  }, []);

  useEffect(() => {
    if (!session?.user || typeof BroadcastChannel === "undefined") return;
    const events = new BroadcastChannel("toksnip-session");
    channel.current = events;
    events.onmessage = event => {
      if (event.data === "signed-out") clearWorkspace();
    };
    return () => { events.close(); channel.current = null; };
  }, [session?.user, clearWorkspace]);

  const finishSignOut = useCallback(() => {
    channel.current?.postMessage("signed-out");
    clearWorkspace();
  }, [clearWorkspace]);

  const refresh = useCallback(async () => {
    if (!auth) {
      setSession(null);
      setLoading(false);
      return null;
    }
    try {
      const response = await auth.adapter.getSession();
      const next = response?.data || null;
      setSession(next);
      setRefused(false);
      return next;
    } catch {
      setSession(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  const signIn = useCallback(async (email, password) => {
    if (!auth) throw new Error("Accounts are not configured for this installation.");
    const response = await auth.adapter.signIn.email({ email, password });
    if (response?.error) throw new Error(authMessage(response, "Sign in failed."));
    await refresh();
  }, [refresh]);

  const signUp = useCallback(async (name, email, password) => {
    if (!auth) throw new Error("Accounts are not configured for this installation.");
    const response = await auth.adapter.signUp.email({ name, email, password });
    if (response?.error) throw new Error(authMessage(response, "Account creation failed."));
    await refresh();
  }, [refresh]);

  const requestReset = useCallback(async (email) => {
    if (!auth) throw new Error("Accounts are not configured for this installation.");
    const response = await auth.adapter.requestPasswordReset({ email, redirectTo: resetPage() });
    if (response?.error) throw new Error(authMessage(response, "Could not send the reset link."));
  }, []);

  const resetPassword = useCallback(async (token, newPassword) => {
    if (!auth) throw new Error("Accounts are not configured for this installation.");
    const response = await auth.adapter.resetPassword({ token, newPassword });
    if (response?.error) {
      throw Object.assign(new Error(authMessage(response, "Could not change the password.")), { code: response.error.code });
    }
  }, []);

  const changeName = useCallback(async (name) => {
    if (!auth) throw new Error("Accounts are not configured for this installation.");
    const response = await auth.adapter.updateUser({ name });
    if (response?.error) throw new Error(authMessage(response, "Could not save your name."));
    setSession((current) => current && { ...current, user: { ...current.user, name } });
  }, []);

  // Also ends every other session, so a stolen password stops working everywhere.
  const changePassword = useCallback(async (currentPassword, newPassword) => {
    if (!auth) throw new Error("Accounts are not configured for this installation.");
    // Neon's client throws a failed request instead of returning it, so take the error from either place.
    const { error } = await auth.adapter.changePassword({ currentPassword, newPassword, revokeOtherSessions: true })
      .catch((issue) => ({ error: issue }));
    if (!error) return;
    // It reports a wrong password as "Invalid email or password", and a lost session as "Unauthorized".
    const wrong = error.code === "invalid_credentials" && !/unauthorized/i.test(error.message);
    throw new Error(wrong ? "Current password is incorrect." : authMessage({ error }, "Could not change the password."));
  }, []);

  const signOut = useCallback(async () => {
    const result = await auth?.adapter.signOut();
    if (result?.error) throw new Error("Sign out failed.");
    finishSignOut();
  }, [finishSignOut]);

  const retrySession = useCallback(() => { setLoading(true); return refresh(); }, [refresh]);

  const request = useCallback(async (path, options = {}) => {
    if (!auth) throw new Error("Accounts are not configured for this installation.");
    const token = await auth.getJWTToken();
    if (!token) {
      setRefused(true);
      throw new Error("Your session expired. Sign in again.");
    }
    const response = await fetch(`${API_URL}${path}`, {
      ...options,
      headers: { ...options.headers, Authorization: `Bearer ${token}` },
    });
    if (response.status === 401) setRefused(true);
    return response;
  }, []);

  // The account page's first load: one request answers every panel, each part handed out once.
  const openDashboard = useCallback(() => {
    if (!opening.current?.unused()) opening.current = loadDashboard(request);
  }, [request]);

  const apiFetch = useCallback(async (path, options = {}) => {
    const ready = options.method ? null : await opening.current?.take(path);
    return ready || request(path, options);
  }, [request]);

  // The session token if signed in, else null; never throws. Lets anonymous features attach it.
  const optionalToken = useCallback(async () => {
    if (!auth || !session) return null;
    try {
      return (await auth.getJWTToken()) || null;
    } catch {
      return null;
    }
  }, [session]);

  const deleteAccount = useCallback(async (password) => {
    if (!auth) throw new Error("Accounts are not configured for this installation.");

    const email = session?.user?.email;
    if (!email) throw new Error("Your session is missing an email address. Sign in again.");
    const verification = await auth.adapter.signIn.email({ email, password });
    if (verification?.error) {
      throw new Error(authMessage(verification, "Current password is incorrect."));
    }

    const response = await apiFetch("/account", { method: "DELETE" });
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      throw new Error(body.detail || "Could not delete your account.");
    }

    // The sign-in is gone on the server; this only clears the browser's cookie.
    try { await auth.adapter.signOut(); } catch { /* there is no session left to end */ }
    finishSignOut();
  }, [apiFetch, finishSignOut, session]);

  const value = useMemo(() => ({
    configured: authConfigured,
    loading,
    refused,
    retrySession,
    session,
    user: session?.user || null,
    refresh,
    signIn,
    signUp,
    requestReset,
    resetPassword,
    changeName,
    changePassword,
    signOut,
    deleteAccount,
    apiFetch,
    openDashboard,
    optionalToken,
  }), [apiFetch, changeName, changePassword, deleteAccount, loading, openDashboard, optionalToken, refresh, refused, requestReset, resetPassword, retrySession, session, signIn, signOut, signUp]);

  return <AuthContext.Provider key={workspace} value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside AuthProvider");
  return value;
}
