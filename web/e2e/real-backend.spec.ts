import { test, expect } from "@playwright/test";

test("real backend sample and manual uploads analyze without invoking translation", async ({ page, request }, testInfo) => {
  test.skip(process.env.TWINRUN_REAL_BACKEND !== "1", "Opt-in: requires a running TwinRun backend.");
  const consoleErrors: string[] = [];
  const pageErrors: string[] = [];
  const forbiddenCalls: string[] = [];
  page.on("console", (message) => { if (message.type() === "error") consoleErrors.push(message.text()); });
  page.on("pageerror", (error) => pageErrors.push(error.message));
  await page.route("**/api/runs**", async (route) => {
    forbiddenCalls.push(route.request().url());
    await route.abort("blockedbyclient");
  });
  const response = await request.get("/api/sample");
  expect(response.ok()).toBe(true);
  const sample = await response.json() as { name: string; source: string; copybooks: Record<string, string>; inputs: Record<string, string> };
  expect(Object.keys(sample.copybooks)).toHaveLength(2);
  expect(Object.keys(sample.inputs)).toContain("input.dat");

  await page.goto("/upload");
  await expect(page.getByText("Server connected", { exact: false })).toBeVisible();
  await page.getByRole("button", { name: "Use sample program" }).click();
  await expect(page.getByText("account.cpy", { exact: true })).toBeVisible();
  await expect(page.getByText("statement.cpy", { exact: true })).toBeVisible();
  await expect(page.getByText("input.dat", { exact: true })).toBeVisible();
  await expect(page.getByRole("checkbox", { name: "I confirm all uploaded" })).toBeChecked();
  await expect(page.getByText("PROGRAM-ID. INTEREST-BATCH.", { exact: false })).toBeVisible();

  // Replace the sample selection with a genuine File upload, then upload its
  // supporting files and explicitly grant public-source consent.
  await page.getByLabel("COBOL source file").setInputFiles({ name: sample.name, mimeType: "text/plain", buffer: Buffer.from(sample.source) });
  await expect(page.getByRole("button", { name: "Continue to analysis" })).toBeDisabled();
  await page.getByLabel("Copybooks", { exact: true }).setInputFiles(Object.entries(sample.copybooks).map(([name, text]) => ({ name, mimeType: "text/plain", buffer: Buffer.from(text) })));
  await page.getByLabel("Seed input files", { exact: true }).setInputFiles(Object.entries(sample.inputs).map(([name, text]) => ({ name, mimeType: "text/plain", buffer: Buffer.from(text) })));
  await page.getByRole("checkbox", { name: "I confirm all uploaded" }).check();
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: "/tmp/opencode/twinrun-real-upload-desktop.png", fullPage: true });

  const analyzed = page.waitForResponse((response) => response.url().endsWith("/api/analyze") && response.request().method() === "POST");
  await page.getByRole("button", { name: "Continue to analysis" }).click();
  const analysisResponse = await analyzed;
  expect(analysisResponse.ok()).toBe(true);
  expect(analysisResponse.request().postDataJSON()).toMatchObject({ name: sample.name, source: sample.source, copybooks: sample.copybooks, inputs: sample.inputs, public_source: true });
  const report = await analysisResponse.json();
  expect(report.unsupported).toEqual([]);
  expect(report.paragraphs).toHaveLength(6);
  expect(report.hazards.length).toBeGreaterThan(0);
  expect(report.hazards.some((hazard: { kind: string }) => hazard.kind === "ROUNDED")).toBe(true);
  expect(report.expanded_source).toContain("01 ACCOUNT-RECORD.");
  expect(report.expanded_source).not.toContain('COPY "account.cpy"');
  await expect(page.getByRole("heading", { name: `Analysis of ${sample.name}` })).toBeVisible();
  await expect(page.getByText("CALCULATE-STATEMENT", { exact: true })).toBeVisible();
  await expect(page.getByText("Unsupported constructs need manual handling:", { exact: false })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Continue to translate and run" })).toBeVisible();
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: "/tmp/opencode/twinrun-real-analysis-desktop.png", fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({ path: "/tmp/opencode/twinrun-real-analysis-mobile.png", fullPage: true });

  expect(forbiddenCalls).toEqual([]);
  expect(pageErrors).toEqual([]);
  expect(consoleErrors).toEqual([]);
  await testInfo.attach("real-analysis-summary", { body: JSON.stringify({ paragraphs: report.paragraphs.length, hazards: report.hazards.length, unsupported: report.unsupported, hazardClasses: [...new Set(report.hazards.map((h: { kind: string }) => h.kind))], consoleErrors, pageErrors, forbiddenCalls }, null, 2), contentType: "application/json" });
});
