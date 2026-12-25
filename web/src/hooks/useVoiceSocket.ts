import { useEffect, useState } from "react";
import type { Status } from "@/lib/connection";
import { getServerUrl, HELLO, type ServerMessage } from "@/lib/protocol";

/** Connects to the voice server and tells the page how it is going. */
export function useVoiceSocket() {
  const [status, setStatus] = useState<Status>("connecting");
  const [errorMessage, setErrorMessage] = useState("");
  const [retryCount, setRetryCount] = useState(0);

  // Runs when the page opens, and again each time retryCount changes.
  useEffect(() => {
    const { protocol, hostname } = window.location;
    const url =
      process.env.NEXT_PUBLIC_WS_URL || getServerUrl(protocol, hostname);
    const socket = new WebSocket(url);

    socket.onopen = () => {
      socket.send(JSON.stringify(HELLO));
    };

    socket.onmessage = (event) => {
      const message: ServerMessage = JSON.parse(event.data);

      if (message.type === "ready") {
        setStatus("connected");
      }
      if (message.type === "error") {
        setErrorMessage(message.message);
        setStatus("refused");
      }
    };

    socket.onclose = () => {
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
    };
  }, [retryCount]);

  function retry() {
    setErrorMessage("");
    setStatus("connecting");
    setRetryCount(retryCount + 1);
  }

  return { status, errorMessage, retry };
}
