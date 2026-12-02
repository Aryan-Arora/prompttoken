import path from "node:path";
import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig(({ mode }) => {
  const frontendEnv = loadEnv(mode, process.cwd(), "");
  const rootEnv = loadEnv(mode, path.resolve(process.cwd(), ".."), "");
  const publicEnv = { ...rootEnv, ...frontendEnv, ...process.env };

  return {
    plugins: [react()],
    server: { port: 5173 },
    define: {
      "import.meta.env.VITE_NEON_AUTH_URL": JSON.stringify(publicEnv.VITE_NEON_AUTH_URL || ""),
      "import.meta.env.VITE_TOKSNIP_OPERATOR_NAME": JSON.stringify(publicEnv.VITE_TOKSNIP_OPERATOR_NAME || ""),
    },
  };
});
