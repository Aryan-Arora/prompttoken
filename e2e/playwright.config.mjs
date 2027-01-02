import { defineConfig } from "@playwright/test";
import { SITE } from "./settings.mjs";

const ci = Boolean(process.env.CI);

export default defineConfig({
  testDir: "tests",
  globalSetup: "./setup.mjs",
  fullyParallel: true,
  forbidOnly: ci,
  retries: 0, // a test that passes only sometimes should be fixed, not repeated
  workers: ci ? 2 : 4,
  timeout: 30_000,
  expect: { timeout: 10_000 },
  reporter: ci ? [["list"], ["github"]] : "list",
  outputDir: ".work/results",
  use: {
    baseURL: SITE,
    channel: "chrome", // already on GitHub's runners, so nothing is downloaded
    ignoreHTTPSErrors: true, // the stand-in sign-in service has a throwaway certificate
    screenshot: "only-on-failure",
    viewport: { width: 1280, height: 900 },
  },
});
