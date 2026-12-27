import assert from "node:assert/strict";
import { test } from "node:test";
import { addMarks, addSentence, addTurn } from "../src/lib/turns.ts";

const MARKS = {
  end_noticed: 1300,
  first_words: 1900,
  first_sentence: 2100,
  first_audio: 2500,
};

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
