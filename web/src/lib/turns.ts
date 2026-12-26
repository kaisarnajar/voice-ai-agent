// Milliseconds since the user stopped talking.
export type Marks = {
  end_noticed?: number; // missing when the server did not hear the last sound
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
  name: "Noticing the end" | "First words" | "First sentence" | "Voice";
  milliseconds: number | null;
};

export function getSteps(marks: Marks): Step[] {
  const { end_noticed, first_words, first_sentence, first_audio } = marks;
  return [
    { name: "Noticing the end", milliseconds: end_noticed ?? null },
    { name: "First words", milliseconds: first_words - (end_noticed ?? 0) },
    { name: "First sentence", milliseconds: first_sentence - first_words },
    { name: "Voice", milliseconds: first_audio - first_sentence },
  ];
}

export function formatSeconds(milliseconds: number | null) {
  if (milliseconds === null) return "unknown";
  return `${(milliseconds / 1000).toFixed(1)} s`;
}
