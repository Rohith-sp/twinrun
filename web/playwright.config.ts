import { defineConfig } from "@playwright/test";

const baseURL = process.env.TWINRUN_WEB_URL || "http://127.0.0.1:3000";
export default defineConfig({
  testDir: "./e2e",
  use: { baseURL, screenshot: "only-on-failure" },
  webServer: { command: `npm run dev -- --hostname 127.0.0.1 --port ${new URL(baseURL).port || "3000"}`, url: `${baseURL}/upload`, reuseExistingServer: !process.env.CI },
});
