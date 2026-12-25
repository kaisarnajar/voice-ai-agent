import { useEffect, useRef, useState } from "react";
import type { Status } from "@/lib/connection";
import { Speaker } from "@/lib/playback";
import {
  getServerUrl,
  HELLO,
  type AudioFrame,
  type ServerMessage,
} from "@/lib/protocol";
import { calculateSpeed, NO_SOUND, type Totals } from "@/lib/stats";
import type { Turn } from "@/lib/turns";

/** What is happening with the current question. */
export type TurnState = "idle" | "listening" | "thinking" | "speaking";

export type VoiceSocket = ReturnType<typeof useVoiceSocket>;

/** Connects to the voice server and tells the page how it is going. */
export function useVoiceSocket() {
  const [status, setStatus] = useState<Status>("connecting");
  const [errorMessage, setErrorMessage] = useState("");
  const [retryCount, setRetryCount] = useState(0);
  const [speed, setSpeed] = useState(NO_SOUND);
  const [roundTrip, setRoundTrip] = useState<number | null>(null);
  const [turnState, setTurnState] = useState<TurnState>("idle");
  const [turnError, setTurnError] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);

  // The connection we may send sound to. Empty until the server says "ready".
  const readySocket = useRef<WebSocket | null>(null);
  const speaker = useRef<Speaker | null>(null);
  const isTalking = useRef(false);

  // Runs when the page opens, and again each time retryCount changes.
  useEffect(() => {
    const { protocol, hostname } = window.location;
    const url =
      process.env.NEXT_PUBLIC_WS_URL || getServerUrl(protocol, hostname);
    const socket = new WebSocket(url);
    socket.binaryType = "arraybuffer";
    let previousTotals: Totals = { frames: 0, bytes: 0 };
    let sampleRate = 0; // of the next answer

    socket.onopen = () => {
      socket.send(JSON.stringify(HELLO));
    };

    socket.onmessage = (event) => {
      if (event.data instanceof ArrayBuffer) {
        setTurnState("speaking");
        speaker.current?.play(event.data, sampleRate, () => setTurnState("idle"));
        return;
      }

      const message: ServerMessage = JSON.parse(event.data);

      if (message.type === "ready") {
        readySocket.current = socket;
        setStatus("connected");
      }
      if (message.type === "stats") {
        setSpeed(calculateSpeed(previousTotals, message));
        previousTotals = message;

        // Stats come once per second, a good moment to measure the round trip.
        // We send the time now, and the server returns it in "pong".
        socket.send(JSON.stringify({ type: "ping", t: performance.now() }));
      }
      if (message.type === "pong") {
        setRoundTrip(performance.now() - message.t);
      }
      if (message.type === "audio_start") {
        sampleRate = message.sample_rate;
        const { question, answer } = message;
        setTurns((turns) => [
          ...turns,
          { id: turns.length, question, answer, marks: null },
        ]);
      }
      if (message.type === "turn_done") {
        const { marks } = message;
        // The times belong to the newest turn.
        setTurns((turns) => [
          ...turns.slice(0, -1),
          { ...turns[turns.length - 1], marks },
        ]);
      }
      if (message.type === "turn_failed") {
        setTurnError(message.message);
        setTurnState("idle");
      }
      if (message.type === "error") {
        setErrorMessage(message.message);
        setStatus("refused");
      }
    };

    function endTurn() {
      readySocket.current = null;
      isTalking.current = false;
      speaker.current?.close();
      speaker.current = null;
    }

    socket.onclose = () => {
      endTurn();
      setTurnState("idle");
      setTurnError("");
      setErrorMessage("");
      setStatus("offline");
    };

    // Clean up when the page closes or we retry. We stop listening first,
    // so the old connection cannot change the status of the new one.
    return () => {
      socket.onopen = null;
      socket.onmessage = null;
      socket.onclose = null;
      socket.close();
      endTurn();
    };
  }, [retryCount]);

  function retry() {
    setErrorMessage("");
    setStatus("connecting");
    setSpeed(NO_SOUND);
    setRoundTrip(null);
    setTurns([]); // a new connection starts a new conversation
    setRetryCount(retryCount + 1);
  }

  /** Sends one microphone frame. Without a ready connection it is dropped. */
  function sendFrame(frame: AudioFrame) {
    readySocket.current?.send(frame);
  }

  function sendMessage(type: "start" | "end_of_speech") {
    readySocket.current?.send(JSON.stringify({ type }));
  }

  function startTalking() {
    speaker.current ??= new Speaker();
    speaker.current.stop(); // the agent stops when the user talks
    isTalking.current = true;
    sendMessage("start");
    setTurnError("");
    setTurnState("listening");
  }

  /** Does nothing if the user is not talking, so it is safe to call twice. */
  function stopTalking() {
    if (!isTalking.current) return;
    isTalking.current = false;
    sendMessage("end_of_speech");
    setTurnState("thinking");
  }

  function stopSpeaking() {
    setTurnError("");
    if (turnState !== "speaking") return;
    speaker.current?.stop();
    setTurnState("idle");
  }

  return {
    status,
    errorMessage,
    retry,
    sendFrame,
    speed,
    roundTrip,
    turnState,
    turnError,
    turns,
    startTalking,
    stopTalking,
    stopSpeaking,
  };
}
