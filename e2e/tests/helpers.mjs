import { createHmac, randomUUID } from "node:crypto";
import { test as base, expect } from "@playwright/test";
import pg from "pg";
import { DATABASE_URL, DODO_WEBHOOK_KEY } from "../settings.mjs";

export { expect };

// Every test fails if a page throws or a script, style or image of ours does not load.
export const test = base.extend({
  page: async ({ page }, use) => {
    const problems = [];
    page.on("pageerror", (error) => problems.push(`Page error: ${error.message}`));
    page.on("console", (message) => {
      // React reports a page that differs from its prebuilt HTML, and the browser a blocked script.
      if (message.type() === "error" && !message.text().startsWith("Failed to load resource")) problems.push(`Console: ${message.text()}`);
    });
    page.on("response", (response) => {
      if (response.status() >= 400 && /\.(js|css|png|webp|svg|woff2)$/.test(new URL(response.url()).pathname)) {
        problems.push(`HTTP ${response.status()}: ${response.url()}`);
      }
    });
    // The page is readable before React takes over, and until then it ignores what a person types or presses.
    for (const name of ["goto", "reload"]) {
      const open = page[name].bind(page);
      page[name] = async (...args) => {
        const response = await open(...args);
        await page.waitForFunction(() => [...document.querySelectorAll("#root :is(button, input, textarea)")]
          .every((element) => Object.keys(element).some((key) => key.startsWith("__reactProps$"))));
        return response;
      };
    }
    await use(page);
    expect(problems).toEqual([]);
  },
});

export const PASSWORD = "a long test password";

export async function signUp(page, path = "/account?mode=signup") {
  const email = `person-${randomUUID()}@example.com`;
  await page.goto(path);
  await fillSignUp(page, email);
  return email;
}

export async function fillSignUp(page, email) {
  await form(page).getByLabel("Display name").fill("Test Person");
  await form(page).getByLabel("Email").fill(email);
  await form(page).getByLabel("Password").fill(PASSWORD);
  await form(page).getByRole("button", { name: "Create account" }).click();
}

export const form = (page) => page.locator("#account-auth-panel");

export async function signIn(page, email, password = PASSWORD) {
  await page.goto("/account");
  await form(page).getByLabel("Email").fill(email);
  await form(page).getByLabel("Password").fill(password);
  await form(page).getByRole("button", { name: "Sign in" }).click();
}

export const section = (page, name) => page.getByRole("region", { name, exact: true });

export async function query(sql, values) {
  const db = new pg.Client({ connectionString: DATABASE_URL });
  await db.connect();
  try {
    return (await db.query(sql, values)).rows;
  } finally {
    await db.end();
  }
}

// A webhook signed the way Dodo signs them (Standard Webhooks).
export function dodoWebhook(request, event, key = DODO_WEBHOOK_KEY) {
  const id = `evt_${randomUUID()}`;
  const at = String(Math.floor(Date.now() / 1000));
  const body = JSON.stringify({ business_id: "bus_test", timestamp: new Date().toISOString(), ...event });
  const signature = createHmac("sha256", Buffer.from(key, "base64")).update(`${id}.${at}.${body}`).digest("base64");
  return request.post("/api/billing/webhook/dodo", {
    data: body,
    headers: { "Content-Type": "application/json", "webhook-id": id, "webhook-timestamp": at, "webhook-signature": `v1,${signature}` },
  });
}
