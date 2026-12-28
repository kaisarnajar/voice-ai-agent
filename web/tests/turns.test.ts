import assert from "node:assert/strict";
import { test } from "node:test";
import { addMarks, addSentence, addTurn, MOST_TURNS, type Turn } from "../src/lib/turns.ts";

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

test("only the newest turns stay, and each keeps its id", () => {
  let turns: Turn[] = [];
  for (let id = 0; id < MOST_TURNS + 3; id++) {
    turns = addSentence(addTurn(turns, `Question ${id}`), `Answer ${id}`);
  }
  turns = addMarks(turns, MARKS);

  assert.equal(turns.length, MOST_TURNS);
  assert.equal(new Set(turns.map((turn) => turn.id)).size, MOST_TURNS);
  assert.equal(turns[0].question, "Question 3");
  assert.equal(turns[0].id, 3);

  const newest = MOST_TURNS + 2;
  assert.deepEqual(turns.at(-1), {
    id: newest,
    question: `Question ${newest}`,
    answer: `Answer ${newest}`,
    marks: MARKS,
  });
});
