import test from "node:test";
import assert from "node:assert/strict";
import { analyzeMoods, runMoods, reviewMoods, uploadMoods } from "./moods.ts";

test("no Pie before Python exists", () => {
  assert.equal(uploadMoods({ error: false, loaded: true }).pie, null);
  assert.deepEqual(analyzeMoods({ error: false, hasSource: true, analyzed: true, unsupported: 2 }), { cob: "alarm", pie: null });
});
test("run: parity both proud", () => {
  assert.deepEqual(runMoods({ hasSource: true, started: true, status: "completed", matched: 5, total: 5 }), { cob: "proud", pie: "proud" });
});
test("run: mismatch alarms Pie, not Cob", () => {
  assert.deepEqual(runMoods({ hasSource: true, started: true, status: "completed", matched: 3, total: 5 }), { cob: "happy", pie: "alarm" });
});
test("run: compile failure alarms Cob only", () => {
  assert.deepEqual(runMoods({ hasSource: true, started: true, status: "failed", error: "cobc compile error" }), { cob: "alarm", pie: null });
});
test("run: completed without result is not celebrated", () => {
  assert.deepEqual(runMoods({ hasSource: true, started: true, status: "completed" }), { cob: "happy", pie: null });
});
test("run: unknown failure blames nobody", () => {
  assert.deepEqual(runMoods({ hasSource: true, started: true, status: "failed", error: "disk full" }), { cob: "happy", pie: null });
});
test("run: unsupported COBOL alarms Cob only", () => {
  assert.deepEqual(runMoods({ hasSource: true, started: true, status: "failed", error: "Unsupported COBOL constructs: []" }), { cob: "alarm", pie: null });
});
test("run: translation failure alarms Pie", () => {
  assert.deepEqual(runMoods({ hasSource: true, started: true, status: "failed", error: "model translation returned invalid code" }), { cob: "happy", pie: "alarm" });
});
test("review follows selected function", () => {
  assert.equal(reviewMoods({ failed: false, ready: true, complete: false, mismatches: 2 }).pie, "alarm");
  assert.deepEqual(reviewMoods({ failed: false, ready: true, complete: true, mismatches: 2 }), { cob: "proud", pie: "proud" });
});
