// One question from the user and the agent's answer.

/** The server's times, in milliseconds since the user let go. */
export type Marks = {
  first_audio: number; // when the voice was ready to start
};

export type Turn = {
  id: number;
  question: string;
  answer: string;
  marks: Marks | null; // null until the server sends the times
};

/** Returns a new list, because React only notices a new one. */
export function addTurn(turns: Turn[], question: string) {
  const newTurn: Turn = { id: turns.length, question, answer: "", marks: null };
  return [...turns, newTurn];
}

/** The answer of the newest turn grows while the agent is writing. */
export function addSentence(turns: Turn[], sentence: string) {
  const olderTurns = turns.slice(0, -1);
  const newestTurn = turns[turns.length - 1];
  const answer = `${newestTurn.answer} ${sentence}`.trim();
  return [...olderTurns, { ...newestTurn, answer }];
}

/** The times always belong to the newest turn. */
export function addMarks(turns: Turn[], marks: Marks) {
  const olderTurns = turns.slice(0, -1);
  const newestTurn = turns[turns.length - 1];
  return [...olderTurns, { ...newestTurn, marks }];
}

/** Example: 1376 becomes "1.4 s". */
export function formatSeconds(milliseconds: number) {
  return `${(milliseconds / 1000).toFixed(1)} s`;
}
