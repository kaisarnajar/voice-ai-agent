import { useCallback, useEffect, useState } from "react";
import type { Connection } from "@/lib/connection";
import { HELLO, socketUrl, type ServerMessage } from "@/lib/protocol";

/** Keeps a connection to the voice server open and reports its state. */
export function useVoiceSocket() {
  const [connection, setConnection] = useState<Connection>({
    status: "connecting",
  });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let current = true; // false once this socket has been replaced
    const update = (next: Connection) => {
      if (current) setConnection(next);
    };

    const url = process.env.NEXT_PUBLIC_WS_URL || socketUrl(window.location);
    const ws = new WebSocket(url);

    ws.onopen = () => ws.send(JSON.stringify(HELLO));
    ws.onclose = () => update({ status: "offline" });
    ws.onmessage = (event) => {
      const message = JSON.parse(event.data) as ServerMessage;
      if (message.type === "ready") update({ status: "connected" });
      if (message.type === "error") {
        update({ status: "refused", reason: message.message });
      }
    };

    return () => {
      current = false;
      ws.close();
    };
  }, [attempt]);

  const retry = useCallback(() => {
    setConnection({ status: "connecting" });
    setAttempt((n) => n + 1);
  }, []);

  return { connection, retry };
}
