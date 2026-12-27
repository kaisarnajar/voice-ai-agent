import type { Marks } from "./timing.ts";

export type Turn = {
  id: number;
  question: string;
  answer: string;
  marks: Marks | null;
};

export function addTurn(turns: Turn[], question: string) {
  const newTurn: Turn = { id: turns.length, question, answer: "", marks: null };
  return [...turns, newTurn];
}

export function addSentence(turns: Turn[], sentence: string) {
  const newestTurn = turns[turns.length - 1];
  const answer = `${newestTurn.answer} ${sentence}`.trim();
  return changeNewest(turns, { answer });
}

export function addMarks(turns: Turn[], marks: Marks) {
  return changeNewest(turns, { marks });
}

function changeNewest(turns: Turn[], changes: Partial<Turn>) {
  const olderTurns = turns.slice(0, -1);
  const newestTurn = turns[turns.length - 1];
  return [...olderTurns, { ...newestTurn, ...changes }];
}
