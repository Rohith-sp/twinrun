import { test, expect } from "@playwright/test";

const source = "       IDENTIFICATION DIVISION.\n       PROGRAM-ID. CALC.\n       PROCEDURE DIVISION.\n       CALC.\n           STOP RUN.";
const fn = {
  id: "calc", name: "CALC", source_lines: [4, 5], cobol: "CALC.\n    STOP RUN.",
  python: "def calc():\n    return 1", trust: "PARTIAL", sensitive: true,
  records: { total: 2, matched: 1, mismatched: 1 }, branch_coverage: { covered: 1, total: 2 },
  mutants: { killed: 1, total: 2, survivors: [{ kind: "rounding" }] },
  diffs: [{ field: "NET", expected: "1.00", actual: "0.99" }], assumptions: ["Decimal arithmetic"],
  explanation: "Rounding needs human review.", model_id: "recorded-test", prompt_hash: "abc123",
};

test("public sample flows through analysis, real-state polling, sensitive review, edits and download", async ({ page }) => {
  let polls = 0;
  let current = structuredClone(fn);
  const decisions: Record<string, unknown>[] = [];
  await page.route("**/api/**", async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path === "/api/health") return route.fulfill({ json: { status: "ok", model_configured: false, credentials_configured: false } });
    if (path === "/api/sample") return route.fulfill({ json: { name: "calc.cbl", source, copybooks: { "rates.cpy": "COPY" }, inputs: { "in.dat": "123" } } });
    if (path === "/api/analyze") {
      expect(route.request().postDataJSON()).toMatchObject({ source, public_source: true, copybooks: { "rates.cpy": "COPY" } });
      return route.fulfill({ json: { expanded_source: source, paragraphs: [{ name: "CALC", start: 4, end: 5, reads: [], writes: [] }], hazards: [], unsupported: [], calls: [], data: [], files: [], source_map: [] } });
    }
    if (path === "/api/runs") {
      expect(route.request().postDataJSON()).toMatchObject({ source, replay: true, generate_inputs: true, repair: true, mutation: true, inputs: { "in.dat": "123" } });
      return route.fulfill({ status: 202, json: { id: "server-run", status: "queued" } });
    }
    if (path.endsWith("/decisions")) {
      const decision = route.request().postDataJSON();
      decisions.push(decision);
      if (decision.kind === "edited") current = { ...current, python: decision.python, records: { total: 2, matched: 2, mismatched: 0 }, diffs: [] };
      return route.fulfill({ json: decision });
    }
    if (path.endsWith("/pack")) return route.fulfill({ contentType: "application/zip", body: "ZIP evidence from server" });
    if (path === "/api/runs/server-run") {
      polls++;
      return route.fulfill({ json: { id: "server-run", status: polls < 2 ? "running" : "completed", stage: polls < 2 ? "translate" : "done", ledger: [], decisions, ...(polls >= 2 ? { result: { matched: current.records.matched, total: 2, replayed: true, functions: [current] } } : {}) } });
    }
    return route.fulfill({ status: 404, json: { detail: "Unexpected endpoint" } });
  });
  await page.goto("/upload");
  await expect(page.getByText("Server connected", { exact: false })).toBeVisible();
  await page.getByRole("button", { name: "Use sample program" }).click();
  await expect(page.getByText("rates.cpy", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Continue to analysis" }).click();
  await expect(page.getByRole("heading", { name: "Analysis of calc.cbl" })).toBeVisible();
  await page.getByRole("link", { name: "Continue to translate and run" }).click();
  await page.getByRole("button", { name: "Start run", exact: true }).click();
  await expect(page.getByText("running · translate", { exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "Open review" })).toBeVisible();
  await page.getByRole("link", { name: "Open review" }).click();
  await expect(page.getByRole("heading", { name: "CALC", exact: true })).toBeVisible();
  await page.getByText("Record diffs (1)", { exact: true }).click();
  await expect(page.getByRole("columnheader", { name: "Expected", exact: true })).toBeVisible();
  await expect(page.getByRole("cell", { name: "NET", exact: true })).toBeVisible();
  await page.getByLabel("Reviewer", { exact: true }).fill("Ada");
  await page.getByLabel("Reason", { exact: true }).fill("Verified decimals");
  await page.getByRole("button", { name: "Accept", exact: true }).click();
  await expect(page.locator('p[role="alert"]')).toContainText("explicit signoff");
  expect(decisions).toHaveLength(0);
  await page.getByRole("checkbox", { name: "I explicitly sign off" }).check();
  await page.getByRole("button", { name: "Accept", exact: true }).click();
  await expect(page.getByText("All 1 functions have a recorded decision.", { exact: false })).toBeVisible();
  expect(decisions[0]).toMatchObject({ function_id: "calc", kind: "accepted", reviewer: "Ada", signoff: true });
  await page.getByRole("button", { name: "Edit Python" }).click();
  await page.getByLabel("Edit Python for CALC").fill("def calc():\n    return 2");
  await page.getByRole("button", { name: "Save Python and rerun" }).click();
  await expect(page.getByText("2/2 records matched", { exact: true })).toBeVisible();
  expect(decisions[1]).toMatchObject({ kind: "edited", python: "def calc():\n    return 2" });
  const downloading = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download evidence ZIP" }).click();
  expect((await downloading).suggestedFilename()).toBe("twinrun-server-run-evidence.zip");
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: "/tmp/opencode/twinrun-review-desktop.png", fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({ path: "/tmp/opencode/twinrun-review-mobile.png", fullPage: true });
});

test("upload errors and mobile source consent remain usable", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.route("**/api/health", (route) => route.fulfill({ status: 503, json: { detail: "Backend offline" } }));
  await page.route("**/api/sample", (route) => route.fulfill({ status: 503, json: { detail: "Sample service unavailable" } }));
  await page.goto("/upload");
  await page.getByRole("button", { name: "Use sample program" }).click();
  await expect(page.locator('p[role="alert"]')).toContainText("Sample service unavailable");
  await page.getByLabel("COBOL source file").setInputFiles({ name: "upload.cbl", mimeType: "text/plain", buffer: Buffer.from(source) });
  await expect(page.getByRole("button", { name: "Continue to analysis" })).toBeDisabled();
  await page.getByRole("checkbox", { name: "I confirm all uploaded" }).check();
  await expect(page.getByRole("button", { name: "Continue to analysis" })).toBeEnabled();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: "/tmp/opencode/twinrun-upload-mobile.png", fullPage: true });
});

test("failed execution exposes backend failure and never enables review", async ({ page }) => {
  await page.addInitScript(() => {
    sessionStorage.setItem("twinrun.source.v2", JSON.stringify({ name: "bad.cbl", text: "SOURCE", sample: false, publicSource: true }));
    sessionStorage.setItem("twinrun.run.v1", "failed-run");
  });
  await page.route("**/api/runs/failed-run", (route) => route.fulfill({ json: { id: "failed-run", status: "failed", stage: "compile", error: "GnuCOBOL compile failed at line 12", ledger: [] } }));
  await page.goto("/run");
  await expect(page.locator('p[role="alert"]')).toContainText("GnuCOBOL compile failed at line 12");
  await expect(page.getByRole("link", { name: "Open review" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Start a new run" })).toBeEnabled();
});

test("binary seed bytes reach analysis unchanged while binary copybooks are rejected", async ({ page }) => {
  await page.route("**/api/health", (route) => route.fulfill({ json: { status: "ok" } }));
  await page.route("**/api/sample", (route) => route.fulfill({ json: { name: "calc.cbl", source, copybooks: {}, inputs: {} } }));
  await page.route("**/api/analyze", (route) => {
    const inputs = route.request().postDataJSON().inputs;
    expect([...inputs["packed.dat"]].map((character) => character.charCodeAt(0))).toEqual([0, 128, 133, 255]);
    return route.fulfill({ json: { expanded_source: source, paragraphs: [], hazards: [], unsupported: [], calls: [], data: [], files: [], source_map: [] } });
  });
  await page.goto("/upload");
  await page.getByRole("button", { name: "Use sample program" }).click();
  await page.getByLabel("Copybooks", { exact: true }).setInputFiles({ name: "bad.cpy", mimeType: "application/octet-stream", buffer: Buffer.from([0, 133]) });
  await expect(page.locator('p[role="alert"]')).toContainText("binary file");
  await page.getByLabel("Seed input files", { exact: true }).setInputFiles({ name: "packed.dat", mimeType: "application/octet-stream", buffer: Buffer.from([0, 128, 133, 255]) });
  await expect(page.getByText("packed.dat", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Continue to analysis" }).click();
  await expect(page.getByRole("heading", { name: "Paragraphs and hazards" })).toBeVisible();
});

test("dense server hazards do not squeeze paragraph metadata into a narrow column", async ({ page }) => {
  await page.addInitScript(() => sessionStorage.setItem("twinrun.source.v2", JSON.stringify({ name: "dense.cbl", text: "SOURCE", sample: false, publicSource: true })));
  await page.route("**/api/analyze", (route) => route.fulfill({ json: {
    expanded_source: source,
    paragraphs: [{ name: "CALCULATE-STATEMENT", start: 1, end: 5, reads: ["BALANCE-AMOUNT", "INTEREST-AMOUNT", "UNSIGNED-INTEREST", "NEW-BALANCE"], writes: ["OUT-BALANCE", "OUT-INTEREST"] }],
    hazards: Array.from({ length: 30 }, (_, i) => ({ id: `h${i}`, kind: "SIZE_ERROR", line: i + 1, paragraph: "CALCULATE-STATEMENT" })),
    unsupported: [], calls: [], data: [], files: [], source_map: [],
  } }));
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/analyze");
  const metadata = page.locator("section ul li > div").first();
  await expect(metadata).toBeVisible();
  expect(await metadata.evaluate((element) => element.getBoundingClientRect().width)).toBeGreaterThan(250);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
});
