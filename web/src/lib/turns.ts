// Milliseconds since Flux said that the user has finished.
export type Marks = {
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
  name: "First words" | "First sentence" | "Voice";
  milliseconds: number;
};

export function getSteps(marks: Marks): Step[] {
  const { first_words, first_sentence, first_audio } = marks;
  return [
    { name: "First words", milliseconds: first_words },
    { name: "First sentence", milliseconds: first_sentence - first_words },
    { name: "Voice", milliseconds: first_audio - first_sentence },
  ];
}

export function formatSeconds(milliseconds: number) {
  return `${(milliseconds / 1000).toFixed(1)} s`;
}
