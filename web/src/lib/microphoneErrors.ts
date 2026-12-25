// The words we show when the microphone does not start.

type MicrophoneProblem = {
  title: string;
  text: string;
};

/**
 * Browsers give each problem a fixed name. We turn it into clear words.
 * "MicrophoneLost" is our own name, for a microphone that stops while in use.
 */
export function explainMicrophoneError(errorName: string): MicrophoneProblem {
  if (errorName === "NotFoundError") {
    return {
      title: "No microphone.",
      text: "We could not find a microphone. Connect one, then try again.",
    };
  }
  if (errorName === "NotAllowedError") {
    return {
      title: "Mic is blocked.",
      text: "Allow the microphone for this page in your browser and system settings, then try again.",
    };
  }
  if (errorName === "NotReadableError") {
    return {
      title: "Mic is busy.",
      text: "Another app may be using the microphone. Close that app, then try again.",
    };
  }
  if (errorName === "MicrophoneLost") {
    return {
      title: "Microphone lost.",
      text: "It was unplugged or turned off. Connect it, then try again.",
    };
  }
  return {
    title: "Mic didn’t start.",
    text: "Something went wrong with the microphone. Check it, then try again.",
  };
}
