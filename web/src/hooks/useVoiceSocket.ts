import { useEffect, useRef, useState } from "react";
import type { Status } from "@/lib/connection";
import {
  getServerUrl,
  HELLO,
  type AudioFrame,
  type ServerMessage,
} from "@/lib/protocol";
import { calculateSpeed, NO_SOUND, type Totals } from "@/lib/stats";

/** Connects to the voice server and tells the page how it is going. */
export function useVoiceSocket() {
  const [status, setStatus] = useState<Status>("connecting");
  const [errorMessage, setErrorMessage] = useState("");
  const [retryCount, setRetryCount] = useState(0);
  const [speed, setSpeed] = useState(NO_SOUND);
  const [roundTrip, setRoundTrip] = useState<number | null>(null);

  // The connection we may send sound to. Empty until the server says "ready".
  const readySocket = useRef<WebSocket | null>(null);

  // Runs when the page opens, and again each time retryCount changes.
  useEffect(() => {
    const { protocol, hostname } = window.location;
    const url =
      process.env.NEXT_PUBLIC_WS_URL || getServerUrl(protocol, hostname);
    const socket = new WebSocket(url);
    let previousTotals: Totals = { frames: 0, bytes: 0 };

    socket.onopen = () => {
      socket.send(JSON.stringify(HELLO));
    };

    socket.onmessage = (event) => {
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
      if (message.type === "error") {
        setErrorMessage(message.message);
        setStatus("refused");
      }
    };

    socket.onclose = () => {
      readySocket.current = null;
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
      readySocket.current = null;
    };
  }, [retryCount]);

  function retry() {
    setErrorMessage("");
    setStatus("connecting");
    setSpeed(NO_SOUND);
    setRoundTrip(null);
    setRetryCount(retryCount + 1);
  }

  /** Sends one microphone frame. Without a ready connection it is dropped. */
  function sendFrame(frame: AudioFrame) {
    readySocket.current?.send(frame);
  }

  return { status, errorMessage, retry, sendFrame, speed, roundTrip };
}
