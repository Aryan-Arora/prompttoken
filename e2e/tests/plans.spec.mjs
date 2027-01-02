// Plans and paying, up to the payment provider's own page. No test reaches Dodo.
import { PRODUCTS } from "../settings.mjs";
import { PASSWORD, dodoWebhook, expect, fillSignUp, section, signUp, test } from "./helpers.mjs";

const pricing = (page) => page.locator("#pricing");

test.beforeEach(async ({ page }) => {
  await page.route("https://pay.toksnip.test/**", (route) => route.fulfill({ contentType: "text/html", body: "<h1>Payment page</h1>" }));
});

// What the browser sent Dodo through our API, read back from the address of the payment page.
async function checkout(page) {
  await page.waitForURL(/pay\.toksnip\.test\/checkout/);
  return JSON.parse(new URL(page.url()).searchParams.get("request"));
}

const subscription = (sent, product, status = "active", more = {}) => ({
  type: `subscription.${status}`,
  data: {
    subscription_id: `sub_${sent.metadata.user_id}`, product_id: product, status, metadata: sent.metadata,
    customer: { customer_id: `cus_${sent.metadata.user_id}` }, cancel_at_next_billing_date: false,
    next_billing_date: new Date(Date.now() + 30 * 864e5).toISOString(), ...more,
  },
});

test("a visitor chooses Pro, signs up, pays, manages and ends the plan", async ({ page, request }) => {
  await page.goto("/");
  await pricing(page).getByRole("link", { name: "Choose Pro" }).click();
  const email = `pro-${Date.now()}@example.com`;
  await fillSignUp(page, email);
  const plan = section(page, "Plan");
  await plan.getByRole("button", { name: /^Pro · / }).click();
  const sent = await checkout(page);
  expect(sent.product_cart).toEqual([{ product_id: PRODUCTS.pro, quantity: 1 }]);
  expect(sent.customer).toEqual({ email });
  expect(sent.metadata.user_id).toBeTruthy();

  // Coming back before Dodo confirms the payment changes nothing.
  await page.goto("/account?billing=returned&status=active");
  await expect(plan).toContainText("Your payment went through");
  const current = plan.locator("dl > div", { hasText: "Current plan" }).locator("dd");
  await expect(current).toHaveText("Free");

  const forged = await dodoWebhook(request, subscription(sent, PRODUCTS.pro), Buffer.from("x".repeat(32)).toString("base64"));
  expect(forged.status()).toBe(400);
  await page.reload();
  await expect(current).toHaveText("Free");

  expect((await dodoWebhook(request, subscription(sent, PRODUCTS.pro))).status()).toBe(200);
  await page.reload();
  await expect(current).toHaveText("Pro");
  await expect(plan).toContainText("50,000,000");
  await expect(plan.getByRole("button", { name: /^Pro · / })).toHaveCount(0); // nobody can pay twice

  // An account that is still being charged cannot be deleted.
  await page.goto("/profile");
  await page.getByRole("button", { name: "Delete account…" }).click();
  await page.getByLabel("Type DELETE to confirm").fill("DELETE");
  await page.getByLabel("Current password").fill(PASSWORD);
  await page.getByRole("button", { name: "Permanently delete account" }).click();
  await expect(page.getByRole("alert")).toContainText("Cancel your paid plan");

  await page.goto("/account");
  await plan.getByRole("button", { name: "Manage billing" }).click();
  await page.waitForURL(/pay\.toksnip\.test\/portal/);
  expect(page.url()).toContain(`cus_${sent.metadata.user_id}`);

  expect((await dodoWebhook(request, subscription(sent, PRODUCTS.pro, "cancelled"))).status()).toBe(200);
  await page.goto("/account");
  await expect(current).toHaveText("Free");
});

test("Choose Team opens the Team checkout", async ({ page }) => {
  await page.goto("/");
  await pricing(page).getByRole("link", { name: "Choose Team" }).click();
  await fillSignUp(page, `team-${Date.now()}@example.com`);
  await section(page, "Plan").getByRole("button", { name: /^Team · / }).click();
  expect((await checkout(page)).product_cart).toEqual([{ product_id: PRODUCTS.team, quantity: 1 }]);
});

for (const [country, label, currency] of [["IN", "₹499 a month", undefined], ["GB", "$12 a month", "USD"]]) {
  test(`a buyer in ${country} sees and is charged the right currency`, async ({ page }) => {
    // Vercel adds this header; here the test does. Only to our API, so sign-in requests stay as they are.
    await page.route("**/api/**", (route) => route.continue({ headers: { ...route.request().headers(), "x-vercel-ip-country": country } }));
    await page.goto("/");
    await expect(pricing(page)).toContainText(label);
    await signUp(page);
    await section(page, "Plan").getByRole("button", { name: `Pro · ${label}` }).click();
    expect((await checkout(page)).billing_currency).toBe(currency);
  });
}

// The home page once asked for early access until the server answered, so a slow reply hid the buy buttons.
for (const [name, answer] of [
  ["has not answered", () => {}],
  ["fails", (route) => route.fulfill({ status: 500, body: "{}" })],
  ["cannot be reached", (route) => route.abort()],
]) {
  test(`plans can be bought when the plan list ${name}`, async ({ page }) => {
    await page.route("**/api/billing/plans", answer);
    await page.goto("/");
    await expect(pricing(page).getByRole("link", { name: "Choose Pro" })).toBeVisible();
    await expect(pricing(page).getByRole("link", { name: "Choose Team" })).toBeVisible();
    await expect(pricing(page)).not.toContainText("Coming soon");
  });
}

test("closing checkout brings back early access", async ({ page }) => {
  const plans = await (await page.request.get("/api/billing/plans")).json();
  await page.route("**/api/billing/plans", (route) => route.fulfill({
    json: { ...plans, billing_enabled: false, currencies: { usd: [], inr: [] } },
  }));
  await page.goto("/");
  await expect(pricing(page).getByRole("link", { name: "Get early access" })).toHaveCount(2);
  await pricing(page).getByLabel("Email").fill("waiting@example.com");
  await pricing(page).getByRole("button", { name: "Tell me when it opens" }).click();
  await expect(pricing(page)).toContainText("You’re on the Pro list.");
});
