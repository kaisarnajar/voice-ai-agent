import { useRef, useState } from "react";
import { useConnection } from "@/hooks/useConnection";
import { Speaker } from "@/lib/playback";
import type { ServerMessage, TurnState } from "@/lib/protocol";
import {
  addMarks,
  addSentence,
  addTurn,
  type LiveText,
  NO_TEXT,
  type Turn,
} from "@/lib/turns";

export type Voice = ReturnType<typeof useVoiceAgent>;

export function useVoiceAgent() {
  const [turnState, setTurnState] = useState<TurnState>("listening");
  const [turnError, setTurnError] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [liveText, setLiveText] = useState<LiveText>(NO_TEXT);

  const speaker = useRef<Speaker | null>(null);

  const connection = useConnection({
    onMessage: handleMessage,
    onSound: playSound,
    onEnd: endTurn,
  });

  function handleMessage(message: ServerMessage) {
    if (message.type === "state") {
      showState(message.state);
    }
    if (message.type === "live_text") {
      setLiveText({ sure: message.sure, guess: message.guess });
    }
    if (message.type === "question") {
      setLiveText(NO_TEXT);
      setTurns((turns) => addTurn(turns, message.text));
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
      setTurnError(message.message);
    }
  }

  function showState(state: TurnState) {
    setTurnState(state);
    if (state === "user_speaking") setTurnError("");
    if (state === "listening") {
      speaker.current?.stop();
      setLiveText(NO_TEXT);
    }
  }

  function playSound(sound: ArrayBuffer) {
    if (!speaker.current?.isActive) return; // the user stopped this answer
    speaker.current.add(sound);
  }

  function finishPlayback() {
    connection.sendMessage("playback_done");
  }

  function endTurn() {
    speaker.current?.close();
    speaker.current = null;
    setLiveText(NO_TEXT);
    setTurnState("listening");
    setTurnError("");
  }

  function readLoudness() {
    return speaker.current?.readLoudness() ?? 0;
  }

  // Call it from a click: browsers block sound before that.
  function allowSound() {
    speaker.current ??= new Speaker();
  }

  function startListening() {
    connection.sendMessage("start");
  }

  function stop() {
    speaker.current?.stop();
    connection.sendMessage("stop");
    setTurnError("");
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
    startListening,
    stop,
    readLoudness,
    retry,
  };
}
