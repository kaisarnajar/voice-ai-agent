// Chooses the big text on the page and the explanation below it.

import type { MicrophoneState } from "@/hooks/useMicrophone";
import type { TurnState } from "@/hooks/useVoiceAgent";
import { STATUS_INFO, type Status } from "@/lib/connection";
import { explainMicrophoneError } from "@/lib/microphoneErrors";

type Situation = {
  status: Status;
  microphoneState: MicrophoneState;
  microphoneError: string;
  turnState: TurnState;
  turnError: string;
};

/** The first problem or activity that fits wins. The connection matters most. */
export function chooseMessage(now: Situation) {
  if (now.status !== "connected") return STATUS_INFO[now.status];

  if (now.microphoneState === "starting") {
    return {
      title: "May I listen?",
      text: "Allow the microphone when your browser asks.",
    };
  }
  if (now.microphoneState === "failed") {
    return explainMicrophoneError(now.microphoneError);
  }

  if (now.turnState === "listening") {
    return { title: "I’m listening.", text: "Let go when you are done." };
  }
  if (now.turnState === "thinking") {
    return { title: "Let me think…", text: "The answer is on its way." };
  }
  if (now.turnState === "speaking") {
    return {
      title: "Speaking.",
      text: "To ask something else, just hold the button again.",
    };
  }
  if (now.turnError) return { title: "Sorry.", text: now.turnError };

  if (now.microphoneState === "on") {
    return { title: "Ask away.", text: "Hold the button, speak, then let go." };
  }
  return STATUS_INFO.connected;
}
