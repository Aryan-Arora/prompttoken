// Starts everything the tests need: an empty database, the sign-in service, the API and the built site.
import { execFileSync, spawn } from "node:child_process";
import { existsSync, mkdirSync, rmSync } from "node:fs";
import pg from "pg";
import { startAuth } from "./auth.mjs";
import {
  API_PORT, AUTH_URL, CERT, DATABASE_URL, DODO_WEBHOOK_KEY, PRODUCTS, SITE, here, root, work,
} from "./settings.mjs";
import { startSite } from "./site.mjs";

const local = `${root}/backend/.venv/bin/python`;
const python = process.env.E2E_PYTHON || (existsSync(local) ? local : "python3");

async function answers(url, child) {
  for (let i = 0; i < 120; i += 1) {
    if (child.exitCode !== null) throw new Error(`The API stopped with code ${child.exitCode}.`);
    try { if ((await fetch(url)).ok) return; } catch { /* not up yet */ }
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  throw new Error(`${url} did not answer.`);
}

export default async function setup() {
  rmSync(work, { recursive: true, force: true });
  mkdirSync(work);
  execFileSync("openssl", ["req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", "/CN=localhost",
    "-addext", "subjectAltName=DNS:localhost", "-keyout", CERT.key, "-out", CERT.cert], { stdio: "ignore" });

  const db = new pg.Client({ connectionString: DATABASE_URL });
  await db.connect();
  await db.query("DROP SCHEMA public CASCADE; CREATE SCHEMA public; DROP SCHEMA IF EXISTS neon_auth CASCADE; CREATE SCHEMA neon_auth");
  await db.end();

  // Only what is named here reaches the API: no real key or database address from this machine can.
  const env = {
    PATH: process.env.PATH, HOME: process.env.HOME, PYTHON_DOTENV_DISABLED: "1", PYTHONPATH: `${root}/backend`,
    DATABASE_URL, NEON_AUTH_BASE_URL: AUTH_URL, SSL_CERT_FILE: CERT.cert, TOKSNIP_SITE_URL: SITE,
    DODO_PAYMENTS_API_KEY: "not-a-real-key", DODO_PAYMENTS_WEBHOOK_KEY: `whsec_${DODO_WEBHOOK_KEY}`,
    DODO_PRODUCT_PRO: PRODUCTS.pro, DODO_PRODUCT_TEAM: PRODUCTS.team,
    HF_HUB_OFFLINE: "1", TRANSFORMERS_OFFLINE: "1", TOKSNIP_RATE_LIMIT_REQUESTS: "100000",
  };
  execFileSync(python, ["-m", "app.migrate"], { cwd: `${root}/backend`, env, stdio: "inherit" });

  const api = spawn(python, ["api.py", String(API_PORT)], { cwd: here, env, stdio: "inherit" });
  const servers = [];
  const stop = async () => {
    api.kill();
    for (const close of servers) await close();
  };
  try {
    execFileSync("npx", ["vite", "build", "--outDir", `${work}/site`, "--emptyOutDir", "--logLevel", "warn"], {
      cwd: `${root}/frontend`, stdio: "inherit",
      env: { ...process.env, VITE_API_URL: "/api", VITE_NEON_AUTH_URL: AUTH_URL, VITE_TOKSNIP_DESKTOP: "" },
    });
    servers.push(await startAuth());
    servers.push(await startSite());
    await answers(`http://127.0.0.1:${API_PORT}/health`, api);
  } catch (error) {
    await stop();
    throw error;
  }
  return stop;
}
