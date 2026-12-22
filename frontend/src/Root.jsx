import { StrictMode } from "react";
import { Analytics } from "@vercel/analytics/react";
import { AuthProvider } from "./AuthContext.jsx";
import App from "./App.jsx";
import { DESKTOP_BUILD } from "./api.js";

// Keep the same component tree for prerendering and hydration (including SVG IDs).
export default function Root({ initialPath }) {
  return (
    <StrictMode>
      <AuthProvider><App initialPath={initialPath} /></AuthProvider>
      {import.meta.env.PROD && import.meta.env.ON_VERCEL && !DESKTOP_BUILD && <Analytics />}
    </StrictMode>
  );
}
