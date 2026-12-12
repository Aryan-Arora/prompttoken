// Feature-use counts for the hosted site (see backend/app/events.py for what is kept).
// Sends only an event name and a few coarse values: never prompt text, file names or account details.
// Nothing is sent in development, in the Mac app, or when Do Not Track / Global Privacy Control is on.
import { API_URL, DESKTOP_BUILD } from "./api.js";

function allowed() {
  if (!import.meta.env.PROD || DESKTOP_BUILD || typeof navigator === "undefined") return false;
  if (navigator.globalPrivacyControl === true) return false;
  const dnt = navigator.doNotTrack || window.doNotTrack;
  return dnt !== "1" && dnt !== "yes";
}

export function track(name, props = {}) {
  if (!allowed()) return;
  try {
    // keepalive lets the request finish if the page is closed right after (like sendBeacon, but with
    // normal CORS handling, which the Mac app's and local builds' separate API origins need).
    fetch(`${API_URL}/events`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, props }),
      keepalive: true,
    }).catch(() => {});
  } catch {
    // analytics must never break the page
  }
}

export function fileType(name) {
  const ext = (name || "").split(".").pop().toLowerCase();
  return ["txt", "log", "md", "csv", "json", "pdf", "docx"].includes(ext) ? ext : "other";
}
