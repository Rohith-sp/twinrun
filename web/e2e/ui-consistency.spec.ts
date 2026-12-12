import { test, expect } from "@playwright/test";

test("completed baseline has honest labels and a blue product shell", async ({ page }) => {
  await page.goto("/dashboard#run=m2_carddemo.B1.0&view=analyze");
  const rail = page.getByRole("navigation", { name: "Job steps and views" });
  await expect(rail.getByRole("button", { name: /STEP010 ANALYZE RC 0004/ })).toBeVisible();
  await expect(page.getByRole("region", { name: "Job card" })).not.toContainText("failed closed");
  await expect(page.getByText("Failed closed: constructs outside the supported subset")).toHaveCount(0);
  await expect(rail.getByRole("button", { name: /STEP070 REPAIR/ })).toContainText("No repair applied");
  await expect(page.locator("[data-dashboard] > header")).toHaveCSS("background-color", "rgb(255, 255, 255)");
});

test("landing content is immediately readable and its example does not invent parity", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveCSS("opacity", "1");
  await expect(page.getByRole("link", { name: "Try the tool", exact: true }).first()).toBeVisible();
  await expect(page.getByLabel("Illustrative rounding difference")).toContainText("COBOL ROUNDED: 0.13");
  await expect(page.getByRole("navigation", { name: "Primary" }).getByRole("link", { name: "How it works" }))
    .toHaveCSS("white-space", "nowrap");
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test("mobile dashboard puts evidence before its expandable job navigation", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/dashboard#run=m1_interest.B0.0&view=analyze");
  await expect(page.getByRole("region", { name: "Job card" })).toBeVisible();
  const job = await page.getByRole("region", { name: "Job card" }).boundingBox();
  expect(job!.y).toBeLessThan(400);
  await page.getByRole("button", { name: "Show job steps" }).click();
  await page.getByRole("navigation", { name: "Job steps and views" })
    .getByRole("button", { name: /STEP020 CORPUS/ }).click();
  await expect(page.getByRole("heading", { name: "Corpus", exact: true })).toBeVisible();
  await expect(page.getByRole("main")).toBeFocused();
  await page.getByRole("button", { name: "Show job steps" }).click();
  await page.getByRole("button", { name: "Run with your key", exact: true }).first().click();
  await expect(page.getByRole("heading", { name: "Run with your key", exact: true })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test("changing steps resets the content scroll so the header never hides the next view", async ({ page }) => {
  await page.goto("/dashboard#run=m1_interest.B0.0&view=analyze");
  const main = page.getByRole("main");
  await main.evaluate((el) => { el.scrollTop = 900; });
  await page.getByRole("navigation", { name: "Job steps and views" })
    .getByRole("button", { name: /STEP020 CORPUS/ }).click();
  await expect.poll(() => main.evaluate((el) => el.scrollTop)).toBe(0);
  expect((await page.getByRole("region", { name: "Job card" }).boundingBox())!.y).toBeGreaterThan(50);
});

test("module tabs work with the keyboard and primary buttons remain legible on hover", async ({ page }) => {
  await page.goto("/dashboard#run=m1_interest.B0.0&view=analyze");
  const tabs = page.getByRole("tablist", { name: "Module map" });
  await tabs.getByRole("tab", { name: "Control flow" }).focus();
  await page.keyboard.press("ArrowRight");
  await expect(tabs.getByRole("tab", { name: "Record layouts" })).toBeFocused();
  await expect(tabs.getByRole("tab", { name: "Record layouts" })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("tabpanel", { name: "Record layouts" })).toBeVisible();
  const next = page.getByRole("button", { name: "Next step" });
  await next.hover();
  await expect(next).toHaveCSS("background-color", "rgb(8, 61, 168)");
  await expect(next).toHaveCSS("color", "rgb(255, 255, 255)");
});
