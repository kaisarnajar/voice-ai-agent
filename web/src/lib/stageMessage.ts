import type { MicrophoneState } from "@/hooks/useMicrophone";
import { STATUS_INFO, type Status } from "./connection.ts";
import { explainMicrophoneError } from "./microphoneErrors.ts";
import type { TurnState } from "@/lib/protocol";

type Situation = {
  status: Status;
  microphoneState: MicrophoneState;
  microphoneError: string;
  turnState: TurnState;
  turnError: string;
  hasEnded: boolean;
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

  if (now.turnState === "user_speaking") {
    return { title: "I’m listening.", text: "When you are done, I will answer." };
  }
  if (now.turnState === "thinking") {
    return { title: "Let me think…", text: "The answer is on its way." };
  }
  if (now.turnState === "speaking") {
    const canStop = now.microphoneState === "on";
    return {
      title: "Speaking.",
      text: canStop ? "Press Stop to end the answer." : "",
    };
  }
  if (now.turnError) return { title: "Sorry.", text: now.turnError };

  if (now.hasEnded) {
    return {
      title: "Goodbye for now.",
      text: "It was quiet for a while. Press Start to go on.",
    };
  }
  if (now.microphoneState === "on") {
    return { title: "Ask away.", text: "Just start talking." };
  }
  return STATUS_INFO.connected;
}
