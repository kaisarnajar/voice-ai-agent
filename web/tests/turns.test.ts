import assert from "node:assert/strict";
import { test } from "node:test";
import { formatSeconds, getSteps } from "../src/lib/turns.ts";

test("each step is the time between two marks", () => {
  const steps = getSteps({ stt_done: 1400, llm_done: 2300, tts_done: 3500 });

  assert.deepEqual(
    steps.map((step) => step.milliseconds),
    [1400, 900, 1200],
  );
});

test("times are easy to read", () => {
  assert.equal(formatSeconds(1376), "1.4 s");
  assert.equal(formatSeconds(40), "0.0 s");
});
