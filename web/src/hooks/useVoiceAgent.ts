import { useRef, useState } from "react";
import { useConnection } from "@/hooks/useConnection";
import { Speaker } from "@/lib/playback";
import type { ServerMessage } from "@/lib/protocol";
import {
  addMarks,
  addSentence,
  addTurn,
  hasWords,
  type LiveText,
  NO_TEXT,
  type Turn,
} from "@/lib/turns";

export type TurnState = "idle" | "listening" | "thinking" | "speaking";

export type Voice = ReturnType<typeof useVoiceAgent>;

export function useVoiceAgent() {
  const [turnState, setTurnState] = useState<TurnState>("idle");
  const [turnError, setTurnError] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [liveText, setLiveText] = useState<LiveText>(NO_TEXT);

  const isTalking = useRef(false);
  const speaker = useRef<Speaker | null>(null);

  const connection = useConnection({
    onMessage: handleMessage,
    onSound: playSound,
    onEnd: endTurn,
  });

  function handleMessage(message: ServerMessage) {
    if (message.type === "live_text") {
      showLiveText({ sure: message.sure, guess: message.guess });
    }
    if (message.type === "question") {
      setLiveText(NO_TEXT);
      setTurns((turns) => addTurn(turns, message.text));
      setTurnError("");
      if (!isTalking.current) setTurnState("thinking");
    }
    if (message.type === "sentence") {
      setTurns((turns) => addSentence(turns, message.text));
    }
    if (message.type === "audio_start") {
      speaker.current?.start(message.sample_rate, finishPlayback);
      setTurns((turns) => addMarks(turns, message.marks));
    }
    if (message.type === "turn_done") {
      speaker.current?.finish();
    }
    if (message.type === "turn_failed") {
      if (isTalking.current) return; // the user has already moved on
      speaker.current?.stop();
      setLiveText(NO_TEXT);
      setTurnError(message.message);
      setTurnState("idle");
    }
  }

  function showLiveText(newText: LiveText) {
    setLiveText(newText);
    // Without the button, the first words tell us that the user is talking.
    if (hasWords(newText)) {
      setTurnState((state) => (state === "idle" ? "listening" : state));
    }
  }

  function playSound(sound: ArrayBuffer) {
    if (!speaker.current?.isActive) return; // the user stopped this answer
    speaker.current.add(sound);
    setTurnState("speaking");
  }

  function finishPlayback() {
    connection.sendMessage("playback_done");
    setTurnState("idle");
  }

  function endTurn() {
    isTalking.current = false;
    speaker.current?.close();
    speaker.current = null;
    setLiveText(NO_TEXT);
    setTurnState("idle");
    setTurnError("");
  }

  function readLoudness() {
    return speaker.current?.readLoudness() ?? 0;
  }

  // Call it from a click: browsers block sound before that.
  function allowSound() {
    speaker.current ??= new Speaker();
  }

  function startTalking() {
    if (isTalking.current) return; // the button and the space bar together
    speaker.current?.stop();
    isTalking.current = true;
    connection.sendMessage("start");
    setTurnError("");
    setTurnState("listening");
  }

  function stopTalking() {
    if (isTalking.current) finishSpeech();
  }

  function finishSpeech() {
    isTalking.current = false;
    connection.sendMessage("end_of_speech");
    setTurnState((state) => (state === "listening" ? "thinking" : state));
  }

  function stopSpeaking() {
    setTurnError("");
    if (turnState !== "speaking") return;
    speaker.current?.stop();
    finishPlayback();
  }

  function retry() {
    setTurns([]);
    connection.retry();
  }

  return {
    connection,
    turnState,
    turnError,
    turns,
    liveText,
    allowSound,
    startTalking,
    stopTalking,
    finishSpeech,
    stopSpeaking,
    readLoudness,
    retry,
  };
}
