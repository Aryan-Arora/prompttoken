// Serves the built site by the rules in vercel.json, so a page that vercel.json does not know is a 404
// here too. Supports the parts of vercel.json that Toksnip uses and stops on anything else.
import { existsSync, readFileSync, statSync } from "node:fs";
import { createServer, request } from "node:http";
import { extname, join, normalize } from "node:path";
import { API_PORT, SITE, root, work } from "./settings.mjs";

const TYPES = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css",
  ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png", ".webp": "image/webp",
  ".jpg": "image/jpeg", ".ico": "image/x-icon", ".woff2": "font/woff2", ".wasm": "application/wasm",
  ".txt": "text/plain", ".md": "text/markdown", ".py": "text/plain", ".xml": "application/xml",
};

// "/:page(a|b).html" and "/account/(.*)", as redirects and headers write them.
function pattern(source) {
  const regex = source.replace(/[.]/g, (dot, at) => (source[at + 1] === "*" ? dot : "\\."))
    .replace(/:(\w+)\(/g, "(?<$1>").replace(/:(\w+)/g, "(?<$1>[^/]+)");
  return new RegExp(`^${regex}$`);
}

export function rules(config = JSON.parse(readFileSync(join(root, "vercel.json"), "utf8"))) {
  const known = ["services", "rewrites", "crons", "headers", "redirects"];
  const extra = Object.keys(config).filter((key) => !known.includes(key));
  if (extra.length) throw new Error(`e2e/site.mjs does not know ${extra.join(", ")} in vercel.json. Teach it first.`);
  return {
    redirects: config.redirects.map((rule) => ({ ...rule, match: pattern(rule.source) })),
    headers: config.headers.map((rule) => ({ ...rule, match: pattern(rule.source) })),
    routes: config.services.frontend.routes.map((rule) => (rule.src ? { ...rule, match: new RegExp(`^(?:${rule.src})$`) } : rule)),
  };
}

const fill = (target, groups, named) => target
  .replace(/\$(\d)/g, (_, n) => groups[n] ?? "").replace(/:(\w+)/g, (all, name) => named?.[name] ?? all);

export async function startSite() {
  const { redirects, headers, routes } = rules();
  const dist = join(work, "site");
  const file = (path) => {
    const found = join(dist, normalize(path === "/" ? "/index.html" : path));
    return found.startsWith(dist) && existsSync(found) && statSync(found).isFile() ? found : null;
  };

  const server = createServer((req, res) => {
    const { pathname, search } = new URL(req.url, SITE);
    const path = decodeURIComponent(pathname);
    const send = (status, name) => {
      const found = file(name);
      if (!found) return res.writeHead(404).end("Not in the build: " + name);
      return res.writeHead(status, { "Content-Type": TYPES[extname(found)] || "application/octet-stream" }).end(readFileSync(found));
    };

    for (const rule of redirects) {
      const match = path.match(rule.match);
      if (match) {
        return res.writeHead(rule.permanent ? 308 : 307, { Location: fill(rule.destination, match, match.groups) + search }).end();
      }
    }
    for (const rule of headers) {
      if (rule.match.test(path)) for (const { key, value } of rule.headers) res.setHeader(key, value);
    }
    if (path === "/api" || path.startsWith("/api/")) {
      const forward = request({
        host: "127.0.0.1", port: API_PORT, method: req.method, path: (pathname.slice(4) || "/") + search, headers: req.headers,
      }, (reply) => {
        res.writeHead(reply.statusCode, reply.headers);
        reply.pipe(res);
      });
      forward.on("error", () => { if (!res.headersSent) res.writeHead(502); res.end(); });
      return req.pipe(forward);
    }
    for (const rule of routes) {
      if (rule.handle === "filesystem") {
        if (file(path)) return send(200, path);
        continue;
      }
      const match = path.match(rule.match);
      if (!match) continue;
      for (const [key, value] of Object.entries(rule.headers || {})) res.setHeader(key, fill(value, match));
      return rule.dest ? send(rule.status || 200, fill(rule.dest, match)) : res.writeHead(rule.status).end();
    }
    return res.writeHead(404).end();
  });
  await new Promise((resolve, reject) => server.once("error", reject).listen(Number(new URL(SITE).port), resolve));
  return async () => {
    server.closeAllConnections();
    server.close();
  };
}
