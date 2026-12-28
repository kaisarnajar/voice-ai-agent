import type { MicrophoneState } from "@/hooks/useMicrophone";
import { STATUS_INFO, type Status } from "./connection.ts";
import { explainMicrophoneError } from "./microphoneErrors.ts";
import type { TurnState } from "@/lib/protocol";

type Situation = {
  status: Status;
  microphoneState: MicrophoneState;
  microphoneError: string;
  isMuted: boolean;
  turnState: TurnState;
  activity: string; // what a tool is doing, or empty
  turnError: string;
  endReason: string | null; // null: the call has not ended
};

// The names come from server/call/end_reason.py.
const END_TEXTS: Record<string, string> = {
  user_said_goodbye: "Thank you for talking with me.",
  silence: "It was quiet for a while.",
  max_duration: "We reached the time limit.",
};

// The names come from server/call/limits.py.
const REFUSAL_TEXTS: Record<string, string> = {
  too_many_calls:
    "Too many people are talking to me right now. Press Start again a little later.",
  spending_limit:
    "I have reached my spending limit for today. Please come back tomorrow.",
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
    return {
      title: "Let me think…",
      text: now.activity || "The answer is on its way.",
    };
  }
  if (now.turnState === "speaking") {
    return { title: "Speaking.", text: now.activity || explainInterruption(now) };
  }
  if (now.turnError) return { title: "Sorry.", text: now.turnError };

  if (now.endReason !== null) {
    const refusal = REFUSAL_TEXTS[now.endReason];
    if (refusal) return { title: "Not right now.", text: refusal };
    const endText = END_TEXTS[now.endReason] ?? "The call has ended.";
    return {
      title: "Goodbye for now.",
      text: `${endText} Press Start to go on.`,
    };
  }
  if (now.isMuted) {
    return { title: "You are muted.", text: "Press Unmute to talk, or type." };
  }
  if (now.microphoneState === "on") {
    return { title: "Ask away.", text: "Just start talking." };
  }
  return STATUS_INFO.connected;
}

function explainInterruption(now: Situation) {
  if (now.microphoneState !== "on") return "";
  if (now.isMuted) return "Press Stop to end the call.";
  return "Just start talking to interrupt me.";
}
