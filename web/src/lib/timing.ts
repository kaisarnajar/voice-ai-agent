// Milliseconds since the user stopped talking.
export type Marks = {
  end_noticed?: number; // missing when the server did not hear the last sound
  first_words: number;
  first_sentence: number;
  first_audio: number;
};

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
