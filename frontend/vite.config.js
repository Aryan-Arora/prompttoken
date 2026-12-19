import path from "node:path";
import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig(({ mode, isSsrBuild, isPreview }) => {
  const frontendEnv = loadEnv(mode, process.cwd(), "");
  const rootEnv = loadEnv(mode, path.resolve(process.cwd(), ".."), "");
  const publicEnv = { ...rootEnv, ...frontendEnv, ...process.env };

  const generate = !isSsrBuild && publicEnv.VITE_TOKSNIP_DESKTOP !== "1";
  let config;
  return {
    appType: isPreview && generate ? "mpa" : "spa",
    build: { manifest: generate },
    plugins: [react(), generate && {
      name: "toksnip-prerender",
      apply: "build",
      configResolved(resolved) { config = resolved; },
      async closeBundle(error) {
        if (!error) {
          const { prerenderSite } = await import("./scripts/prerender.mjs");
          await prerenderSite(config);
        }
      },
    }],
    server: { port: 5173 },
    define: {
      "import.meta.env.ON_VERCEL": JSON.stringify(process.env.VERCEL === "1"),
      "import.meta.env.VITE_NEON_AUTH_URL": JSON.stringify(publicEnv.VITE_NEON_AUTH_URL || ""),
      "import.meta.env.VITE_TOKSNIP_OPERATOR_NAME": JSON.stringify(publicEnv.VITE_TOKSNIP_OPERATOR_NAME || ""),
    },
  };
});
