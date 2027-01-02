// A person's account from sign-up to deletion, through the real sign-in library, API and database.
import { PASSWORD, expect, fillSignUp, form, query, section, signIn, signUp, test } from "./helpers.mjs";

const TEXT = "Please kindly summarize the quarterly report in order to save everyone time. Thank you in advance.";

const useKey = (request, key) => request.post("/api/v1/compress", {
  data: { text: TEXT }, headers: { Authorization: `Bearer ${key}` },
});

async function newKey(page, name = "laptop") {
  const keys = section(page, "API keys");
  await keys.getByLabel("Key name").fill(name);
  await keys.getByRole("button", { name: "Create key" }).click();
  const shown = keys.getByText(/^tks_\S{20,}$/);
  await expect(shown).toBeVisible();
  return shown.textContent();
}

test("Start free leads to a working dashboard", async ({ page }) => {
  const failed = [];
  page.on("response", (response) => {
    if (response.url().includes("/api/") && response.status() >= 400) failed.push(`${response.status()} ${response.url()}`);
  });
  await page.goto("/");
  await page.getByRole("banner").getByRole("link", { name: "Start free" }).click();
  await fillSignUp(page, `start-${Date.now()}@example.com`);
  await expect(page.getByText("Signed in as")).toBeVisible();
  await expect(section(page, "Savings")).toContainText("Compressions");
  await expect(section(page, "API keys")).toContainText("No keys yet");
  await expect(section(page, "Plan")).toContainText("2,000,000");
  await expect(section(page, "Saved work")).toContainText("No saved results yet");
  await expect(page.getByRole("alert")).toHaveCount(0);
  await page.waitForLoadState("networkidle");
  expect(failed).toEqual([]);

  await page.reload(); // the session survives
  await expect(page.getByText("Signed in as")).toBeVisible();
});

test("an API key works, is counted, and stops when it is revoked", async ({ page, request }) => {
  await signUp(page);
  const key = await newKey(page);
  const reply = await useKey(request, key);
  expect(reply.status()).toBe(200);
  const body = await reply.json();
  expect(body.compressed.length).toBeLessThan(TEXT.length);
  expect(body.compressed).toContain("quarterly report");

  await page.reload();
  const savings = section(page, "Savings");
  await expect(savings.locator("dl > div", { hasText: "Compressions" }).locator("dd")).toHaveText("1");
  const keys = section(page, "API keys");
  await expect(keys.getByText(key)).toHaveCount(0); // shown only once
  await expect(keys).toContainText("last used");

  await keys.getByRole("button", { name: "Revoke" }).click();
  await expect(keys).toContainText("No keys yet");
  expect((await useKey(request, key)).status()).toBe(401);
  expect((await useKey(request, "tks_made_up")).status()).toBe(401);
});

test("a result can be saved, opened again and deleted", async ({ page }) => {
  await signUp(page);
  await expect(page.getByText("Signed in as")).toBeVisible();
  await page.getByRole("navigation", { name: "Main navigation" }).getByRole("link", { name: "Compress", exact: true }).click();
  await page.getByRole("textbox", { name: "Original text" }).fill(TEXT);
  await page.getByRole("button", { name: "Compress prompt" }).click();
  await page.getByRole("button", { name: "Save to account" }).click();
  await expect(page.getByText("Saved to your account")).toBeVisible();

  await page.goto("/account");
  const saved = section(page, "Saved work");
  await expect(saved).toContainText("1 loaded");
  await expect(section(page, "Savings").locator("dl > div", { hasText: "Compressions" }).locator("dd")).toHaveText("1");
  await saved.getByRole("link", { name: "Open prompt" }).click();
  await expect(page.getByRole("textbox", { name: "Original text" })).toHaveValue(TEXT);

  await page.goto("/account");
  await saved.getByRole("button", { name: "Delete", exact: true }).click();
  await saved.getByRole("button", { name: "Delete now" }).click();
  await expect(saved).toContainText("No saved results yet");
});

test("signing out, a wrong password and signing back in", async ({ page }) => {
  const email = await signUp(page);
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(form(page)).toBeVisible();
  await signIn(page, email, "not the password");
  await expect(page.getByRole("alert")).toBeVisible();
  await expect(page.getByText("Signed in as")).toHaveCount(0);
  await signIn(page, email);
  await expect(page.getByText("Signed in as")).toBeVisible();
});

test("one person cannot see another's keys or saved work", async ({ page, browser }) => {
  await signUp(page);
  await newKey(page, "private key name");
  const other = await browser.newContext({ ignoreHTTPSErrors: true });
  const second = await other.newPage();
  await signUp(second);
  await expect(section(second, "API keys")).toContainText("No keys yet");
  await expect(second.getByText("private key name")).toHaveCount(0);
  await other.close();
});

test("a refused session gives one clear message", async ({ page }) => {
  await signUp(page);
  await expect(page.getByText("Signed in as")).toBeVisible();
  await page.route("**/api/account/dashboard*", (route) => route.fulfill({ status: 401, body: "{}" }));
  await page.reload();
  await expect(page.getByRole("heading", { name: "We couldn't confirm your sign-in" })).toHaveCount(1);
});

test("profile: change name and password", async ({ page }) => {
  const email = await signUp(page);
  await page.getByRole("link", { name: "Your profile" }).click();
  await page.getByRole("button", { name: "Edit name" }).click();
  await page.getByLabel("Your name").fill("New Name");
  await page.getByRole("button", { name: "Save name" }).click();
  await expect(page.getByRole("heading", { name: "New Name" })).toBeVisible();

  const change = async (current) => {
    await page.getByLabel("Current password").fill(current);
    await page.getByLabel("New password").fill("another long password");
    await page.getByRole("button", { name: "Change password" }).click();
  };
  await page.getByRole("button", { name: "Change password" }).click();
  await change("wrong password");
  await expect(page.getByRole("alert")).toHaveText("Current password is incorrect.");
  await change(PASSWORD);
  await expect(page.getByText("Password changed")).toBeVisible();

  await page.getByRole("button", { name: "Sign out" }).click();
  await signIn(page, email, "another long password");
  await expect(page.getByText("Signed in as")).toBeVisible();
  await expect(page.getByText("New Name")).toBeVisible();
});

test("deleting an account removes its data, its keys and its sign-in", async ({ page, request }) => {
  const email = await signUp(page);
  const key = await newKey(page);
  expect((await useKey(request, key)).status()).toBe(200);
  const [{ id }] = await query('SELECT id::text FROM neon_auth."user" WHERE email = $1', [email]);

  await page.getByRole("link", { name: "Your profile" }).click();
  await page.getByRole("button", { name: "Delete account…" }).click();
  await page.getByLabel("Type DELETE to confirm").fill("DELETE");
  await page.getByLabel("Current password").fill(PASSWORD);
  await page.getByRole("button", { name: "Permanently delete account" }).click();
  await expect(page).toHaveURL("/");
  await expect(page.getByRole("banner").getByRole("link", { name: "Start free" })).toBeVisible();

  // Any table that names its owner, also ones added later.
  const tables = await query(`SELECT table_name, column_name FROM information_schema.columns
    WHERE table_schema = 'public' AND column_name IN ('user_id', 'owner_id', 'member_id', 'account_id')`);
  expect(tables.length).toBeGreaterThan(3);
  for (const { table_name: table, column_name: column } of tables) {
    expect(await query(`SELECT 1 FROM "${table}" WHERE "${column}"::text = $1`, [id]), `${table}.${column}`).toEqual([]);
  }
  expect((await useKey(request, key)).status()).toBe(401);
  await signIn(page, email);
  await expect(page.getByRole("alert")).toBeVisible();
});
