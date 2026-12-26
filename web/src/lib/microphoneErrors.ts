type MicrophoneProblem = {
  title: string;
  text: string;
};

const PROBLEMS: Record<string, MicrophoneProblem> = {
  NotFoundError: {
    title: "No microphone.",
    text: "We could not find a microphone. Connect one, then try again.",
  },
  NotAllowedError: {
    title: "Mic is blocked.",
    text: "Allow the microphone for this page in your browser and system settings, then try again.",
  },
  NotReadableError: {
    title: "Mic is busy.",
    text: "Another app may be using the microphone. Close that app, then try again.",
  },
  // Our own name. The others come from the browser.
  MicrophoneLost: {
    title: "Microphone lost.",
    text: "It was unplugged or turned off. Connect it, then try again.",
  },
};

const UNKNOWN_PROBLEM: MicrophoneProblem = {
  title: "Mic didn’t start.",
  text: "Something went wrong with the microphone. Check it, then try again.",
};

export function explainMicrophoneError(errorName: string): MicrophoneProblem {
  return PROBLEMS[errorName] ?? UNKNOWN_PROBLEM;
}
