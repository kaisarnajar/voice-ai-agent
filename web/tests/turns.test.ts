import assert from "node:assert/strict";
import { test } from "node:test";
import {
  addMarks,
  addSentence,
  addTurn,
  formatSeconds,
  getSteps,
  hasWords,
} from "../src/lib/turns.ts";

const MARKS = {
  stt_done: 500,
  first_words: 1100,
  first_sentence: 1300,
  first_audio: 1700,
};

test("each step is the time between two marks", () => {
  assert.deepEqual(
    getSteps(MARKS).map((step) => step.milliseconds),
    [500, 600, 200, 400],
  );
});

test("times are easy to read", () => {
  assert.equal(formatSeconds(1376), "1.4 s");
  assert.equal(formatSeconds(40), "0.0 s");
});

test("the answer grows and the times go to the newest turn", () => {
  const first = addSentence(addTurn([], "One?"), "1.");
  let turns = addTurn(first, "Two?");
  turns = addSentence(turns, "2.");
  turns = addSentence(turns, "Is that right?");
  turns = addMarks(turns, MARKS);

  assert.deepEqual(turns, [
    { id: 0, question: "One?", answer: "1.", marks: null },
    {
      id: 1,
      question: "Two?",
      answer: "2. Is that right?",
      marks: MARKS,
    },
  ]);
  assert.equal(first.length, 1); // the old list did not change
});

test("the live text shows as soon as there is one word", () => {
  assert.equal(hasWords({ sure: "", guess: "" }), false);
  assert.equal(hasWords({ sure: "", guess: "Tell" }), true);
  assert.equal(hasWords({ sure: "Tell me.", guess: "" }), true);
});
