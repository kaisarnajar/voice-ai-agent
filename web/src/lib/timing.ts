// Milliseconds since the user stopped talking.
export type Marks = {
  end_noticed?: number; // missing when the server did not hear the last sound
  first_words: number;
  first_sentence: number;
  first_audio: number;
  answer_audio?: number; // only when a short line came before the answer
};

type Step = {
  name: "Noticing the end" | "First words" | "First sentence" | "Voice" | "The answer";
  milliseconds: number | null;
};

export function getSteps(marks: Marks): Step[] {
  const { end_noticed, first_words, first_sentence, first_audio } = marks;
  const steps: Step[] = [
    { name: "Noticing the end", milliseconds: end_noticed ?? null },
    { name: "First words", milliseconds: first_words - (end_noticed ?? 0) },
    { name: "First sentence", milliseconds: first_sentence - first_words },
    { name: "Voice", milliseconds: first_audio - first_sentence },
  ];
  if (marks.answer_audio !== undefined) {
    const milliseconds = marks.answer_audio - first_audio;
    steps.push({ name: "The answer", milliseconds });
  }
  return steps;
}

export function getWait(marks: Marks) {
  return marks.answer_audio ?? marks.first_audio;
}

export function formatSeconds(milliseconds: number | null) {
  if (milliseconds === null) return "unknown";
  return `${(milliseconds / 1000).toFixed(1)} s`;
}
