import { useRef, useState } from "react";
import { useConnection } from "@/hooks/useConnection";
import { Speaker } from "@/lib/playback";
import type { ServerMessage } from "@/lib/protocol";
import { addMarks, addTurn, type Turn } from "@/lib/turns";

/** What is happening with the current question. */
export type TurnState = "idle" | "listening" | "thinking" | "speaking";

export type Voice = ReturnType<typeof useVoiceAgent>;

/** The conversation: the user talks, the agent thinks, then it speaks. */
export function useVoiceAgent() {
  const [turnState, setTurnState] = useState<TurnState>("idle");
  const [turnError, setTurnError] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);

  const isTalking = useRef(false);
  const speaker = useRef<Speaker | null>(null);
  const sampleRate = useRef(0); // of the next answer

  const connection = useConnection({
    onMessage: handleMessage,
    onSound: playAnswer,
    onEnd: endTurn,
  });

  function handleMessage(message: ServerMessage) {
    if (message.type === "audio_start") {
      sampleRate.current = message.sample_rate;
      setTurns((turns) => addTurn(turns, message.question, message.answer));
    }
    if (message.type === "turn_done") {
      setTurns((turns) => addMarks(turns, message.marks));
    }
    if (message.type === "turn_failed") {
      setTurnError(message.message);
      setTurnState("idle");
    }
  }

  function playAnswer(sound: ArrayBuffer) {
    setTurnState("speaking");
    speaker.current?.play(sound, sampleRate.current, () => {
      setTurnState("idle");
    });
  }

  /** The connection is gone, so nobody can talk or answer any more. */
  function endTurn() {
    isTalking.current = false;
    speaker.current?.close();
    speaker.current = null;
    setTurnState("idle");
    setTurnError("");
  }

  function readLoudness() {
    return speaker.current?.readLoudness() ?? 0;
  }

  function startTalking() {
    if (isTalking.current) return; // the button and the space bar together
    speaker.current ??= new Speaker();
    speaker.current.stop(); // the agent stops when the user talks
    isTalking.current = true;
    connection.sendMessage("start");
    setTurnError("");
    setTurnState("listening");
  }

  /** Does nothing if the user is not talking, so it is safe to call twice. */
  function stopTalking() {
    if (!isTalking.current) return;
    isTalking.current = false;
    connection.sendMessage("end_of_speech");
    setTurnState("thinking");
  }

  function stopSpeaking() {
    setTurnError("");
    if (turnState !== "speaking") return;
    speaker.current?.stop();
    setTurnState("idle");
  }

  function retry() {
    setTurns([]); // a new connection starts a new conversation
    connection.retry();
  }

  return {
    connection,
    turnState,
    turnError,
    turns,
    startTalking,
    stopTalking,
    stopSpeaking,
    readLoudness,
    retry,
  };
}
