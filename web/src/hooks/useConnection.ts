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
  onEnd: () => void;
};

export function useConnection(events: ConnectionEvents) {
  const [status, setStatus] = useState<Status>("connecting");
  const [errorMessage, setErrorMessage] = useState("");
  const [retryCount, setRetryCount] = useState(0);
  const [speed, setSpeed] = useState(NO_SOUND);
  const [roundTrip, setRoundTrip] = useState<number | null>(null);

  // Empty until the server says "ready".
  const readySocket = useRef<WebSocket | null>(null);

  // With useEffectEvent, the connection stays open when these change.
  const onMessage = useEffectEvent(events.onMessage);
  const onSound = useEffectEvent(events.onSound);
  const onEnd = useEffectEvent(events.onEnd);

  function reset(newStatus: Status) {
    setStatus(newStatus);
    setErrorMessage("");
    setSpeed(NO_SOUND);
    setRoundTrip(null);
  }

  const onClose = useEffectEvent(() => reset("offline"));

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
      switch (message.type) {
        case "ready":
          readySocket.current = socket;
          setStatus("connected");
          break;
        case "error":
          setErrorMessage(message.message);
          setStatus("refused");
          break;
        case "stats":
          setSpeed(calculateSpeed(previousTotals, message));
          previousTotals = message;
          // The server returns this time in "pong".
          socket.send(JSON.stringify({ type: "ping", t: performance.now() }));
          break;
        case "pong":
          setRoundTrip(performance.now() - message.t);
          break;
      }
      onMessage(message);
    };

    socket.onclose = () => {
      readySocket.current = null;
      onClose();
      onEnd();
    };

    return () => {
      // The old connection must not change the status of the new one.
      socket.onopen = null;
      socket.onmessage = null;
      socket.onclose = null;
      socket.close();
      readySocket.current = null;
      onEnd();
    };
  }, [retryCount]);

  function retry() {
    reset("connecting");
    setRetryCount(retryCount + 1);
  }

  function sendFrame(frame: AudioFrame) {
    readySocket.current?.send(frame);
  }

  function sendMessage(message: ClientMessage) {
    readySocket.current?.send(JSON.stringify(message));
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
