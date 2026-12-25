// One question from the user and the agent's answer.

/** The server's times, in milliseconds since the user let go. */
export type Marks = {
  stt_done: number; // we know what the user said
  first_words: number;
  first_sentence: number;
  first_audio: number; // the voice is ready to start
};

export type Turn = {
  id: number;
  question: string;
  answer: string;
  marks: Marks | null; // null until the server sends the times
};

/** What the user has said so far, while they are still talking. */
export type LiveText = {
  sure: string; // never changes any more
  guess: string; // may still change
};

export const NO_TEXT: LiveText = { sure: "", guess: "" };

/** During silence, both texts are empty. */
export function hasWords(liveText: LiveText) {
  return liveText.sure !== "" || liveText.guess !== "";
}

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

export type Step = {
  name: "Speech to text" | "First words" | "First sentence" | "Voice";
  milliseconds: number;
};

/**
 * What happens before the first sound, one step after another. The marks count
 * from the start. So one step is the gap between two marks.
 */
export function getSteps(marks: Marks): Step[] {
  const { stt_done, first_words, first_sentence, first_audio } = marks;
  return [
    { name: "Speech to text", milliseconds: stt_done },
    { name: "First words", milliseconds: first_words - stt_done },
    { name: "First sentence", milliseconds: first_sentence - first_words },
    { name: "Voice", milliseconds: first_audio - first_sentence },
  ];
}

/** Example: 1376 becomes "1.4 s". */
export function formatSeconds(milliseconds: number) {
  return `${(milliseconds / 1000).toFixed(1)} s`;
}
