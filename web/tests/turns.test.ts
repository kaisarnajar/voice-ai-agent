import assert from "node:assert/strict";
import { test } from "node:test";
import {
  addMarks,
  addSentence,
  addTurn,
  formatSeconds,
} from "../src/lib/turns.ts";

test("times are easy to read", () => {
  assert.equal(formatSeconds(1376), "1.4 s");
  assert.equal(formatSeconds(40), "0.0 s");
});

test("the answer grows and the times go to the newest turn", () => {
  const first = addSentence(addTurn([], "One?"), "1.");
  let turns = addTurn(first, "Two?");
  turns = addSentence(turns, "2.");
  turns = addSentence(turns, "Is that right?");
  turns = addMarks(turns, { first_audio: 900 });

  assert.deepEqual(turns, [
    { id: 0, question: "One?", answer: "1.", marks: null },
    {
      id: 1,
      question: "Two?",
      answer: "2. Is that right?",
      marks: { first_audio: 900 },
    },
  ]);
  assert.equal(first.length, 1); // the old list did not change
});
