import { useRef, useState } from "react";
import { useConnection } from "@/hooks/useConnection";
import { Speaker } from "@/lib/speaker";
import {
  readSoundMessage,
  type ServerMessage,
  type TurnState,
} from "@/lib/protocol";
import { addMarks, addSentence, addTurn, type Turn } from "@/lib/turns";

export type Voice = ReturnType<typeof useVoiceAgent>;

export function useVoiceAgent() {
  const [turnState, setTurnState] = useState<TurnState>("listening");
  const [turnError, setTurnError] = useState("");
  const [endReason, setEndReason] = useState<string | null>(null);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [liveText, setLiveText] = useState("");
  const [activity, setActivity] = useState("");
  const [needsYes, setNeedsYes] = useState(false);

  const speaker = useRef<Speaker | null>(null);

  const connection = useConnection({
    onMessage: handleMessage,
    onSound: playSound,
    onEnd: endTurn,
  });

  function handleMessage(message: ServerMessage) {
    switch (message.type) {
      case "state":
        showState(message.state);
        break;
      case "live_text":
        setLiveText(message.text);
        break;
      case "activity":
        setActivity(message.text);
        break;
      case "question":
        setNeedsYes(false);
        setLiveText("");
        setTurns((turns) => addTurn(turns, message.text));
        break;
      case "sentence":
        setTurns((turns) => addSentence(turns, message.text));
        break;
      case "audio_start":
        startPlayback(message.reply_id, message.sample_rate);
        setTurns((turns) => addMarks(turns, message.marks));
        break;
      case "answer_start":
        setTurns((turns) => addMarks(turns, message.marks));
        break;
      case "pause":
        speaker.current?.pause();
        break;
      case "resume":
        speaker.current?.resume();
        break;
      case "stop_playback":
        connection.sendMessage({
          type: "playback_stopped",
          reply_id: message.reply_id,
          heard_seconds: stopPlayback(),
        });
        break;
      case "turn_done":
        speaker.current?.finish(message.reply_id);
        setNeedsYes(message.needs_yes);
        break;
      case "call_ended":
        setEndReason(message.reason);
        setNeedsYes(false);
        setTurnError("");
        break;
      case "turn_failed":
        setTurnError(message.message);
        break;
    }
  }

  function showState(state: TurnState) {
    setTurnState(state);
    if (state === "user_speaking") setTurnError("");
    if (state === "listening") {
      stopPlayback();
      setLiveText("");
    }
  }

  function playSound(data: ArrayBuffer) {
    const { replyId, sound } = readSoundMessage(data);
    speaker.current?.add(replyId, sound);
  }

  function startPlayback(replyId: number, sampleRate: number) {
    speaker.current?.start(replyId, sampleRate, {
      onStart: (secondsFromNow) =>
        connection.sendMessage({
          type: "sound_started",
          reply_id: replyId,
          seconds_from_now: secondsFromNow,
        }),
      onEnd: () =>
        connection.sendMessage({ type: "playback_done", reply_id: replyId }),
    });
  }

  function stopPlayback() {
    return speaker.current?.stop() ?? 0;
  }

  function endTurn() {
    speaker.current?.close();
    speaker.current = null;
    setLiveText("");
    setActivity("");
    setNeedsYes(false);
    setTurnState("listening");
    setTurnError("");
    setEndReason(null);
  }

  function readLoudness() {
    return speaker.current?.readLoudness() ?? 0;
  }

  // Call it from a click: browsers block sound before that.
  function allowSound() {
    speaker.current ??= new Speaker();
    setEndReason(null);
  }

  function startListening() {
    connection.sendMessage({ type: "start" });
  }

  function stop() {
    connection.sendMessage({ type: "stop", heard_seconds: stopPlayback() });
    setTurnError("");
    setNeedsYes(false);
  }

  function noteMute(is_muted: boolean) {
    connection.sendMessage({ type: "mute", is_muted });
  }

  function noteTyping() {
    connection.sendMessage({ type: "typing" });
  }

  function sendText(text: string) {
    const heard_seconds = stopPlayback();
    connection.sendMessage({ type: "typed_text", text, heard_seconds });
  }

  function retry() {
    setTurns([]);
    connection.retry();
  }

  return {
    connection,
    turnState,
    turnError,
    endReason,
    turns,
    liveText,
    activity,
    needsYes,
    allowSound,
    startListening,
    stop,
    noteMute,
    noteTyping,
    sendText,
    readLoudness,
    retry,
  };
}
