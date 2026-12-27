import assert from "node:assert/strict";
import { test } from "node:test";
import { formatSeconds, getSteps, getWait } from "../src/lib/timing.ts";

const MARKS = {
  end_noticed: 1300,
  first_words: 1900,
  first_sentence: 2100,
  first_audio: 2500,
};

test("each step is the time between two marks", () => {
  assert.deepEqual(
    getSteps(MARKS).map((step) => step.milliseconds),
    [1300, 600, 200, 400],
  );
});

test("the first step is unknown when the server did not hear the voice", () => {
  const marks = { first_words: 600, first_sentence: 800, first_audio: 1200 };
  assert.deepEqual(
    getSteps(marks).map((step) => step.milliseconds),
    [null, 600, 200, 400],
  );
});

test("the answer is one more step when a short line came first", () => {
  const marks = { ...MARKS, answer_audio: 7000 };
  const steps = getSteps(marks);
  assert.equal(steps.length, 5);
  assert.deepEqual(steps[4], { name: "The answer", milliseconds: 4500 });
  assert.equal(getWait(marks), 7000);
  assert.equal(getWait(MARKS), 2500);
});

test("times are easy to read", () => {
  assert.equal(formatSeconds(1376), "1.4 s");
  assert.equal(formatSeconds(40), "0.0 s");
  assert.equal(formatSeconds(null), "unknown");
});
