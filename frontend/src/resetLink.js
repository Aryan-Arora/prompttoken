// A password reset email opens /account?reset=1&token=… (or &error=… when the link is no longer valid).
// The token can change a password, so it is read once and taken out of the address bar here, before
// page analytics starts. main.jsx imports this file first for that reason.
let link = null;

if (typeof window !== "undefined") {
  const url = new URL(window.location.href);
  if (url.searchParams.has("reset")) {
    link = { token: url.searchParams.get("error") ? "" : url.searchParams.get("token") || "" };
    for (const name of ["reset", "token", "error"]) url.searchParams.delete(name);
    window.history.replaceState(window.history.state, "", url.pathname + url.search + url.hash);
  }
}

export const resetLink = () => link;
export const clearResetLink = () => { link = null; };
export const resetPage = () => `${window.location.origin}/account?reset=1`;
