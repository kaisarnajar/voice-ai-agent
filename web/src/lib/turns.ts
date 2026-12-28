import type { Marks } from "./timing.ts";

export const MOST_TURNS = 50; // about ten minutes, and older ones leave the page

export type Turn = {
  id: number;
  question: string;
  answer: string;
  marks: Marks | null;
};

export function addTurn(turns: Turn[], question: string) {
  const newestId = turns.at(-1)?.id ?? -1;
  const newTurn: Turn = { id: newestId + 1, question, answer: "", marks: null };
  return [...turns, newTurn].slice(-MOST_TURNS);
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
