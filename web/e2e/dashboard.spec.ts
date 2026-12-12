import { test, expect } from "@playwright/test";

// Uses the recorded runs in public/demo; no backend needed except where mocked.

test("recorded run: job steps carry condition codes and every step renders evidence", async ({ page }) => {
  await page.goto("/dashboard#run=m1_interest.B0.0&view=analyze");
  const rail = page.getByRole("navigation", { name: "Job steps and views" });
  await expect(rail.getByRole("button", { name: /STEP050 EXECUTE RC 0008/ })).toBeVisible();
  await expect(page.getByRole("img", { name: "Paragraph call graph" })).toBeVisible();

  for (const [step, evidence] of [
    ["CORPUS", /hand-written seed records/],
    ["ORACLE", /COBOL statements executed/],
    ["TRANSLATE", /COBOL ↔ Python by paragraph/],
    ["EXECUTE", /records differing/],
    ["HOLDOUT", /held-out records/i],
    ["TRUST", /Why .* is/],
    ["EVIDENCE", /Provenance/],
  ] as const) {
    await rail.getByRole("button", { name: new RegExp(`STEP\\d+ ${step}`) }).click();
    await expect(page.getByText(evidence).first()).toBeVisible();
  }
  // A differing record splits by its layout and names the field.
  await rail.getByRole("button", { name: /STEP050 EXECUTE/ }).click();
  await expect(page.getByText("OUT-NEXT-DATE · differs")).toBeVisible();
});

test("compare: configurations, seeds vs generated corpus, and translation diff", async ({ page }) => {
  await page.goto("/dashboard#run=m1_interest.B0.0&view=compare");
  await expect(page.getByRole("cell", { name: /B1 one-shot \+ repair/ })).toBeVisible();
  await expect(page.getByText("failed closed").first()).toBeVisible();

  await page.getByRole("tab", { name: "Seeds vs generated corpus" }).click();
  await expect(page.getByRole("row", { name: /8 hand-written seed records.*8\/8/ })).toBeVisible();
  await expect(page.getByRole("cell", { name: "285/296" })).toBeVisible();

  await page.getByRole("tab", { name: "Translation vs translation" }).click();
  await page.getByRole("button", { name: "One-shot vs repaired" }).click();
  await expect(page.getByText(/unchanged lines/).first()).toBeVisible();
});

test("fail-closed module shows unsupported constructs and flushes later steps", async ({ page }) => {
  await page.goto("/dashboard#run=m2_carddemo.twinrun.0&view=analyze");
  await expect(page.getByText(/Failed closed: constructs outside the supported subset/)).toBeVisible();
  await expect(page.getByRole("button", { name: /STEP040 TRANSLATE FLUSH/ })).toBeVisible();
});

test("live: models are listed from the provider, and a submitted run opens in the step view", async ({ page }) => {
  await page.route("**/llm/models", (route) => {
    const body = route.request().postDataJSON();
    expect(body).toMatchObject({ preset: "anthropic", apiKey: "sk-ant-test" });
    return route.fulfill({ json: { models: [{ id: "claude-opus-5-5", label: "Claude Opus 5.5" }, { id: "claude-sonnet-5-5" }] } });
  });
  const recorded = await (await page.request.get("/demo/runs/m1_interest.twinrun.0.json")).json();
  let sent: Record<string, unknown> | null = null;
  await page.route("**/api/**", (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path === "/api/health") return route.fulfill({ json: { status: "ok", provider: "gemini", model_configured: true, credentials_configured: false } });
    if (path === "/api/runs") { sent = route.request().postDataJSON(); return route.fulfill({ status: 202, json: { id: "abc123", status: "queued" } }); }
    if (path === "/api/runs/abc123/bundle") return route.fulfill({ json: { ...recorded, id: "abc123", label: {}, config: { ...recorded.config, model: "claude-opus-5-5" } } });
    return route.fulfill({ status: 404, json: { detail: "not mocked" } });
  });
  await page.goto("/dashboard#view=live");
  await page.getByRole("button", { name: "Run with your key" }).first().click();
  await expect(page.getByText("connected")).toBeVisible();
  await page.getByLabel("Provider").selectOption("anthropic");
  await page.getByLabel("API key").fill("sk-ant-test");
  await page.getByRole("button", { name: "Fetch models" }).click();
  await expect(page.getByText("2 models available to this key")).toBeVisible();
  await expect(page.getByLabel("Model")).toHaveValue("claude-opus-5-5");
  await page.getByRole("button", { name: "Submit job" }).click();
  await expect(page.getByRole("button", { name: /STEP050 EXECUTE RC 0000/ })).toBeVisible();
  expect(sent).toMatchObject({ llm: { provider: "anthropic", model: "claude-opus-5-5", api_key: "sk-ant-test" }, public_source: true });
  // The key is never written to localStorage.
  expect(await page.evaluate(() => localStorage.getItem("twinrun.settings"))).not.toContain("sk-ant-test");
});

test("live: the user's own pasted COBOL is what gets submitted, with no sample inputs", async ({ page }) => {
  const recorded = await (await page.request.get("/demo/runs/m1_interest.twinrun.0.json")).json();
  let sent: Record<string, unknown> | null = null;
  await page.route("**/api/**", (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path === "/api/health") return route.fulfill({ json: { status: "ok", provider: "gemini", model_configured: true, credentials_configured: false } });
    if (path === "/api/runs") { sent = route.request().postDataJSON(); return route.fulfill({ status: 202, json: { id: "own1", status: "queued" } }); }
    if (path === "/api/runs/own1/bundle") return route.fulfill({ json: { ...recorded, id: "own1", label: {} } });
    return route.fulfill({ status: 404, json: { detail: "not mocked" } });
  });
  await page.goto("/dashboard#view=live");
  await page.getByRole("button", { name: "Run with your key" }).first().click();
  await expect(page.getByText("connected")).toBeVisible();
  const mine = "       IDENTIFICATION DIVISION.\n       PROGRAM-ID. MINE.\n       PROCEDURE DIVISION.\n       MAIN.\n           STOP RUN.\n";
  await page.getByRole("textbox", { name: "COBOL source" }).fill(mine);
  await page.getByLabel("API key").fill("k");
  await page.getByLabel("Model").fill("some-model");
  await page.getByRole("button", { name: "Submit job" }).click();
  await expect(page.getByRole("button", { name: /STEP050 EXECUTE RC 0000/ })).toBeVisible();
  expect(sent).toMatchObject({ source: mine, copybooks: {}, inputs: {}, public_source: true });
});
