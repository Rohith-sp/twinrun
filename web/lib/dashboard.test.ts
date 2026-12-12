import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { steps, jobRC } from "../components/dashboard/steps.ts";
import type { Bundle } from "../components/dashboard/types.ts";

function recorded(name: string): Bundle {
  return JSON.parse(readFileSync(new URL(`../public/demo/runs/${name}.json`, import.meta.url), "utf8"));
}

test("completed B1 verification warns about the subset without claiming it failed closed", () => {
  const bundle = recorded("m2_carddemo.B1.0");
  const list = steps(bundle);
  assert.equal(list.find((s) => s.id === "analyze")?.rc, 4);
  assert.doesNotMatch(list.find((s) => s.id === "analyze")?.summary ?? "", /failed closed/);
  assert.notEqual(jobRC(list), 12);
});

test("repair started without an applied repair must never claim one was applied", () => {
  const bundle = recorded("m2_carddemo.B1.0");
  const repair = steps(bundle).find((s) => s.id === "repair");
  assert.doesNotMatch(repair?.summary ?? "", /1 repair applied/);
  assert.match(repair?.summary ?? "", /no repair applied/i);
});

test("actual TwinRun subset rejection remains failed closed", () => {
  const list = steps(recorded("m2_carddemo.twinrun.0"));
  assert.equal(list.find((s) => s.id === "analyze")?.rc, 12);
  assert.equal(list.find((s) => s.id === "translate")?.rc, "FLUSH");
});

test("a still-running repair reports progress, not an applied change", () => {
  const bundle = recorded("m2_carddemo.B1.0");
  bundle.status = "running";
  bundle.stage = "repair";
  bundle.result = null;
  assert.match(steps(bundle).find((s) => s.id === "repair")?.summary ?? "", /in progress/i);
});
