import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App.jsx";
import { AuthProvider } from "./AuthContext.jsx";
import { Analytics } from "@vercel/analytics/react";
import { DESKTOP_BUILD } from "./api.js";
import "./App.css";

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <AuthProvider><App /></AuthProvider>
    {/* Cookieless page-view counts on the hosted site only; prompt text is never in a URL. */}
    {import.meta.env.PROD && !DESKTOP_BUILD && <Analytics />}
  </React.StrictMode>
);
