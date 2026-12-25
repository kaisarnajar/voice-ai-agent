// One question from the user and the agent's answer.

/** When each step finished, in milliseconds since the user let go. */
export type Marks = {
  stt_done: number;
  llm_done: number;
  tts_done: number;
};

export type Turn = {
  id: number;
  question: string;
  answer: string;
  marks: Marks | null; // null until the server sends the times
};

/** Returns a new list, because React only notices a new one. */
export function addTurn(turns: Turn[], question: string, answer: string) {
  const newTurn: Turn = { id: turns.length, question, answer, marks: null };
  return [...turns, newTurn];
}

/** The times always belong to the newest turn. */
export function addMarks(turns: Turn[], marks: Marks) {
  const olderTurns = turns.slice(0, -1);
  const newestTurn = turns[turns.length - 1];
  return [...olderTurns, { ...newestTurn, marks }];
}

export type Step = {
  name: "Speech to text" | "Answer" | "Voice";
  milliseconds: number;
};

/** The marks count from the start. So one step is the gap between two marks. */
export function getSteps(marks: Marks): Step[] {
  return [
    { name: "Speech to text", milliseconds: marks.stt_done },
    { name: "Answer", milliseconds: marks.llm_done - marks.stt_done },
    { name: "Voice", milliseconds: marks.tts_done - marks.llm_done },
  ];
}

/** Example: 1376 becomes "1.4 s". */
export function formatSeconds(milliseconds: number) {
  return `${(milliseconds / 1000).toFixed(1)} s`;
}
