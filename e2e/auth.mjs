// A stand-in for Neon Auth. Neon runs Better Auth and keeps its tables in the neon_auth schema of our
// database, so this runs the same library on the same schema, with tokens shaped like Neon's.
import { readFileSync } from "node:fs";
import { createServer } from "node:https";
import { betterAuth } from "better-auth";
import { getMigrations } from "better-auth/db/migration";
import { toNodeHandler } from "better-auth/node";
import { jwt } from "better-auth/plugins";
import pg from "pg";
import { AUTH_ORIGIN, AUTH_PORT, AUTH_URL, CERT, DATABASE_URL, SITE } from "./settings.mjs";

export async function startAuth() {
  const pool = new pg.Pool({ connectionString: DATABASE_URL, options: "-c search_path=neon_auth" });
  const options = {
    baseURL: AUTH_URL,
    basePath: new URL(AUTH_URL).pathname,
    secret: "browser-test-secret-that-protects-nothing",
    database: pool,
    trustedOrigins: [SITE],
    rateLimit: { enabled: false },
    telemetry: { enabled: false },
    emailAndPassword: { enabled: true },
    advanced: {
      database: { generateId: "uuid" },
      defaultCookieAttributes: { sameSite: "none", secure: true }, // the site and Neon are different sites
    },
    plugins: [jwt({
      jwks: { jwksPath: "/.well-known/jwks.json", keyPairConfig: { alg: "EdDSA", crv: "Ed25519" } },
      // Neon sets both to the origin of the auth address. The API once refused every token over `aud`.
      jwt: {
        issuer: AUTH_ORIGIN, audience: AUTH_ORIGIN, expirationTime: "15m",
        definePayload: ({ user }) => ({ email: user.email, name: user.name, role: "authenticated" }),
      },
    })],
  };
  await (await getMigrations(options)).runMigrations();
  const handle = toNodeHandler(betterAuth(options));

  const server = createServer({ key: readFileSync(CERT.key), cert: readFileSync(CERT.cert) }, (req, res) => {
    if (req.headers.origin === SITE) {
      res.setHeader("Access-Control-Allow-Origin", SITE);
      res.setHeader("Access-Control-Allow-Credentials", "true");
      res.setHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
      res.setHeader("Access-Control-Allow-Headers", req.headers["access-control-request-headers"] || "content-type");
      res.setHeader("Access-Control-Expose-Headers", "set-auth-jwt");
    }
    if (req.method === "OPTIONS") return res.writeHead(204).end();
    return handle(req, res);
  });
  await new Promise((resolve, reject) => server.once("error", reject).listen(AUTH_PORT, resolve));
  return async () => {
    server.closeAllConnections();
    server.close();
    await pool.end();
  };
}
