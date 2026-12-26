import { useEffect, useEffectEvent, useRef, useState } from "react";
import type { Status } from "@/lib/connection";
import {
  getServerUrl,
  HELLO,
  type AudioFrame,
  type ClientMessage,
  type ServerMessage,
} from "@/lib/protocol";
import { calculateSpeed, NO_SOUND, type Totals } from "@/lib/stats";

type ConnectionEvents = {
  onMessage: (message: ServerMessage) => void;
  onSound: (sound: ArrayBuffer) => void;
  onEnd: () => void; // the connection is gone
};

/** Connects to the voice server, and measures how well the connection works. */
export function useConnection(events: ConnectionEvents) {
  const [status, setStatus] = useState<Status>("connecting");
  const [errorMessage, setErrorMessage] = useState("");
  const [retryCount, setRetryCount] = useState(0);
  const [speed, setSpeed] = useState(NO_SOUND);
  const [roundTrip, setRoundTrip] = useState<number | null>(null);

  // The connection we may send sound to. Empty until the server says "ready".
  const readySocket = useRef<WebSocket | null>(null);

  // useEffectEvent: the connection stays open when these functions change.
  const onMessage = useEffectEvent(events.onMessage);
  const onSound = useEffectEvent(events.onSound);
  const onEnd = useEffectEvent(events.onEnd);

  // Runs when the page opens, and again each time retryCount changes.
  useEffect(() => {
    const { protocol, hostname } = window.location;
    const url =
      process.env.NEXT_PUBLIC_WS_URL || getServerUrl(protocol, hostname);
    const socket = new WebSocket(url);
    socket.binaryType = "arraybuffer";
    let previousTotals: Totals = { frames: 0, bytes: 0 };

    socket.onopen = () => {
      socket.send(JSON.stringify(HELLO));
    };

    socket.onmessage = (event) => {
      if (event.data instanceof ArrayBuffer) {
        onSound(event.data);
        return;
      }

      const message: ServerMessage = JSON.parse(event.data);
      if (message.type === "ready") {
        readySocket.current = socket;
        setStatus("connected");
      }
      if (message.type === "error") {
        setErrorMessage(message.message);
        setStatus("refused");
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
      onMessage(message);
    };

    socket.onclose = () => {
      readySocket.current = null;
      setErrorMessage("");
      setSpeed(NO_SOUND);
      setRoundTrip(null);
      setStatus("offline");
      onEnd();
    };

    // Clean up when the page closes or we retry. We stop listening first,
    // so the old connection cannot change the status of the new one.
    return () => {
      socket.onopen = null;
      socket.onmessage = null;
      socket.onclose = null;
      socket.close();
      readySocket.current = null;
      onEnd();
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

  function sendMessage(type: ClientMessage) {
    readySocket.current?.send(JSON.stringify({ type }));
  }

  return {
    status,
    errorMessage,
    speed,
    roundTrip,
    retry,
    sendFrame,
    sendMessage,
  };
}
