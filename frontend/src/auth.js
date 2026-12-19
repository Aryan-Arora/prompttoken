import { createInternalNeonAuth } from "@neondatabase/auth";
import { BetterAuthReactAdapter } from "@neondatabase/auth/react/adapters";

const authUrl = import.meta.env.VITE_NEON_AUTH_URL?.replace(/\/$/, "");

function validAuthUrl(value) {
  try {
    return new URL(value).protocol === "https:";
  } catch {
    return false;
  }
}

export const authConfigured = validAuthUrl(authUrl);
export const auth = !import.meta.env.SSR && authConfigured
  ? createInternalNeonAuth(authUrl, { adapter: BetterAuthReactAdapter() })
  : null;
