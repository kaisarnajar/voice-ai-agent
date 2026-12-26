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
    return { title: "I’m listening.", text: "When you are done, I will answer." };
  }
  if (now.turnState === "thinking") {
    return { title: "Let me think…", text: "The answer is on its way." };
  }
  if (now.turnState === "speaking") {
    return {
      title: "Speaking.",
      text: "To ask something else, just hold to talk again.",
    };
  }
  if (now.turnError) return { title: "Sorry.", text: now.turnError };

  if (now.microphoneState === "on") {
    return { title: "Ask away.", text: "Just start talking, or hold the button." };
  }
  return STATUS_INFO.connected;
}
