// Milliseconds since the user stopped talking.
export type Marks = {
  silence_done: number; // 0 with the button
  stt_done: number;
  first_words: number;
  first_sentence: number;
  first_audio: number;
};

export type Turn = {
  id: number;
  question: string;
  answer: string;
  marks: Marks | null;
};

export type LiveText = {
  sure: string;
  guess: string; // may still change
};

export const NO_TEXT: LiveText = { sure: "", guess: "" };

export function hasWords(liveText: LiveText) {
  return liveText.sure !== "" || liveText.guess !== "";
}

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

type Step = {
  name: "Silence" | "Speech to text" | "First words" | "First sentence" | "Voice";
  milliseconds: number;
};

export function getSteps(marks: Marks): Step[] {
  const { silence_done, stt_done, first_words, first_sentence, first_audio } =
    marks;
  return [
    { name: "Silence", milliseconds: silence_done },
    { name: "Speech to text", milliseconds: stt_done - silence_done },
    { name: "First words", milliseconds: first_words - stt_done },
    { name: "First sentence", milliseconds: first_sentence - first_words },
    { name: "Voice", milliseconds: first_audio - first_sentence },
  ];
}

export function formatSeconds(milliseconds: number) {
  return `${(milliseconds / 1000).toFixed(1)} s`;
}
