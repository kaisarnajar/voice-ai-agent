import { useRef, useState } from "react";
import { useConnection } from "@/hooks/useConnection";
import { Speaker } from "@/lib/playback";
import {
  readSoundMessage,
  type ServerMessage,
  type TurnState,
} from "@/lib/protocol";
import {
  addMarks,
  addSentence,
  addTurn,
  type Turn,
} from "@/lib/turns";

export type Voice = ReturnType<typeof useVoiceAgent>;

export function useVoiceAgent() {
  const [turnState, setTurnState] = useState<TurnState>("listening");
  const [turnError, setTurnError] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [liveText, setLiveText] = useState("");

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
      setLiveText(message.text);
    }
    if (message.type === "question") {
      setLiveText("");
      setTurns((turns) => addTurn(turns, message.text));
    }
    if (message.type === "sentence") {
      setTurns((turns) => addSentence(turns, message.text));
    }
    if (message.type === "audio_start") {
      const replyId = message.reply_id;
      speaker.current?.start(replyId, message.sample_rate, () =>
        finishPlayback(replyId),
      );
      setTurns((turns) => addMarks(turns, message.marks));
    }
    if (message.type === "pause") {
      speaker.current?.pause();
    }
    if (message.type === "resume") {
      speaker.current?.resume();
    }
    if (message.type === "stop_playback") {
      connection.sendMessage({
        type: "playback_stopped",
        reply_id: message.reply_id,
        heard_seconds: speaker.current?.stop() ?? 0,
      });
    }
    if (message.type === "turn_done") {
      speaker.current?.finish(message.reply_id);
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
      setLiveText("");
    }
  }

  function playSound(data: ArrayBuffer) {
    const { replyId, sound } = readSoundMessage(data);
    speaker.current?.add(replyId, sound);
  }

  function finishPlayback(replyId: number) {
    connection.sendMessage({ type: "playback_done", reply_id: replyId });
  }

  function endTurn() {
    speaker.current?.close();
    speaker.current = null;
    setLiveText("");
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
    connection.sendMessage({ type: "start" });
  }

  function stop() {
    const heardSeconds = speaker.current?.stop() ?? 0;
    connection.sendMessage({ type: "stop", heard_seconds: heardSeconds });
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
