import { test } from "node:test";
import assert from "node:assert/strict";
import { api, payloadFor, validateDecision, readFiles, pollRun, latestDecisions } from "./api.ts";

test("source payload includes copybooks, seeds and explicit public consent", () => {
  assert.deepEqual(payloadFor({ name: "p.cbl", text: "SOURCE", sample: false, copybooks: { "x.cpy": "COPY" }, inputs: { "in.dat": "123" }, publicSource: true }), {
    name: "p.cbl", source: "SOURCE", copybooks: { "x.cpy": "COPY" }, inputs: { "in.dat": "123" }, public_source: true,
  });
  assert.throws(() => payloadFor({ name: "x", text: "x", sample: false }), /public/i);
});

test("HTTP errors expose backend detail instead of returning fake data", async () => {
  await assert.rejects(api("/analyze", {}, async () => new Response(JSON.stringify({ detail: "Missing COPY book" }), { status: 422 })), /Missing COPY book/);
});

test("requests use same-origin API and preserve JSON payload", async () => {
  let path = "";
  let body = "";
  const result = await api<{ id: string }>("/runs", { method: "POST", body: JSON.stringify({ source: "A" }) }, async (url, init) => {
    path = String(url); body = String(init?.body);
    return Response.json({ id: "real-run" });
  });
  assert.equal(path, "/api/runs");
  assert.equal(body, '{"source":"A"}');
  assert.equal(result.id, "real-run");
});

test("polling observes actual server stages until completed", async () => {
  const stages: string[] = [];
  let calls = 0;
  const run = await pollRun("r1", (r) => stages.push(r.stage), new AbortController().signal, async () => {
    calls++;
    return Response.json({ id: "r1", status: calls === 1 ? "running" : "completed", stage: calls === 1 ? "translate" : "done", ledger: [] });
  }, 0);
  assert.equal(run.status, "completed");
  assert.deepEqual(stages, ["translate", "done"]);
});

test("failed runs never become successful results", async () => {
  await assert.rejects(pollRun("r", () => {}, new AbortController().signal, async () => Response.json({ id: "r", status: "failed", stage: "compile", error: "GnuCOBOL unavailable", ledger: [] }), 0), /GnuCOBOL unavailable/);
});

test("sensitive approval requires reviewer reason and explicit signoff", () => {
  assert.match(validateDecision(true, { kind: "accepted", reviewer: "Ada", reason: "Checked rounding", signoff: false }) ?? "", /signoff/i);
  assert.match(validateDecision(false, { kind: "rejected", reviewer: "", reason: "", signoff: false }) ?? "", /reviewer/i);
  assert.equal(validateDecision(true, { kind: "edited", reviewer: "Ada", reason: "Checked rounding", signoff: true, python: "def p(): pass" }), null);
  assert.match(validateDecision(false, { kind: "edited", reviewer: "Ada", reason: "Fix", signoff: false, python: "" }) ?? "", /python/i);
});

test("supporting uploads reject binary files and preserve filenames", async () => {
  assert.deepEqual(await readFiles([new File(["abc"], "PAY.cpy")]), { "PAY.cpy": "abc" });
  await assert.rejects(readFiles([new File(["\0"], "bad.dat")]), /binary/i);
  await assert.rejects(readFiles([new File(["a"], "same"), new File(["b"], "same")]), /duplicate/i);
});

test("binary seed inputs preserve every byte as its latin1 ordinal", async () => {
  const bytes = new Uint8Array([0x00, 0x41, 0x80, 0x85, 0xff]);
  const loaded = await readFiles([new File([bytes], "packed.dat")], "bytes");
  assert.deepEqual([...loaded["packed.dat"]].map((character) => character.charCodeAt(0)), [...bytes]);
  assert.deepEqual(await readFiles([new File(["123\n"], "input.dat")], "bytes"), { "input.dat": "123\n" });
});

test("binary copybooks remain rejected when seed byte mode is available", async () => {
  await assert.rejects(readFiles([new File([new Uint8Array([0x00, 0x85])], "packed.cpy")]), /binary/i);
});

test("review state uses the latest server decision, including persisted edits", () => {
  assert.deepEqual(latestDecisions([
    { function_id: "gross", kind: "accept" },
    { function_id: "gross", kind: "edit", reviewer: "Ada" },
    { function_id: "tax", kind: "reject" },
  ]), { gross: "edited", tax: "rejected" });
});
