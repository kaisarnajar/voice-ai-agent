import assert from "node:assert/strict";
import { test } from "node:test";
import {
  addMarks,
  addSentence,
  addTurn,
  formatSeconds,
  getSteps,
} from "../src/lib/turns.ts";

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

test("times are easy to read", () => {
  assert.equal(formatSeconds(1376), "1.4 s");
  assert.equal(formatSeconds(40), "0.0 s");
  assert.equal(formatSeconds(null), "unknown");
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
  assert.equal(first.length, 1);
});
