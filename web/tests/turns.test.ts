import assert from "node:assert/strict";
import { test } from "node:test";
import { addMarks, addTurn, formatSeconds, getSteps } from "../src/lib/turns.ts";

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

test("the times go to the newest turn", () => {
  const marks = { stt_done: 1, llm_done: 2, tts_done: 3 };
  const first = addTurn([], "One?", "1.");
  const both = addTurn(first, "Two?", "2.");

  assert.deepEqual(addMarks(both, marks), [
    { id: 0, question: "One?", answer: "1.", marks: null },
    { id: 1, question: "Two?", answer: "2.", marks },
  ]);
  assert.equal(first.length, 1); // the old list did not change
});
