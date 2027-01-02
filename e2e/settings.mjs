// Addresses and made-up secrets shared by the test servers and the tests. Nothing here is a real key.
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

export const here = dirname(fileURLToPath(import.meta.url));
export const root = join(here, "..");
export const work = join(here, ".work"); // the built site and a throwaway certificate

export const SITE = "http://localhost:5173"; // one of TRUSTED_BROWSER_ORIGINS in backend/app/origins.py
export const API_PORT = 8765;
export const AUTH_PORT = 9443;
export const AUTH_ORIGIN = `https://localhost:${AUTH_PORT}`;
export const AUTH_URL = `${AUTH_ORIGIN}/neondb/auth`;
export const CERT = { key: join(work, "key.pem"), cert: join(work, "cert.pem") };

export const DODO_WEBHOOK_KEY = Buffer.from("browser-test-webhook-key-32-byte").toString("base64");
export const PRODUCTS = { pro: "pdt_browser_pro", team: "pdt_browser_team" };

export const DATABASE_URL = process.env.E2E_DATABASE_URL
  || "postgresql://postgres:postgres@localhost:5432/toksnip_e2e";

// These tests create and delete accounts, so they only ever run against a database on this machine.
const database = new URL(DATABASE_URL);
if (!["localhost", "127.0.0.1", "[::1]"].includes(database.hostname) || !/e2e|test/.test(database.pathname)
  || database.searchParams.has("host")) {
  throw new Error("E2E_DATABASE_URL must be a local database with e2e or test in its name.");
}
