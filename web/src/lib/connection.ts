// The state of the connection to the voice server, and how we describe it.

export type Connection =
  | { status: "connecting" | "connected" | "offline" }
  | { status: "refused"; reason: string };

export type Status = Connection["status"];

export const STATUS_LABEL: Record<Status, string> = {
  connecting: "Connecting",
  connected: "Connected",
  offline: "Offline",
  refused: "Refused",
};

/** The words shown to the user for each state. */
export function describe(connection: Connection) {
  switch (connection.status) {
    case "connecting":
      return {
        title: "One moment…",
        text: "Connecting to the voice server.",
        canRetry: false,
      };
    case "connected":
      return {
        title: "Hello there.",
        text: "The voice server is ready. Talking is not available yet.",
        canRetry: false,
      };
    case "offline":
      return {
        title: "No connection.",
        text: "The voice server is not answering. Check that it is running, then try again.",
        canRetry: true,
      };
    case "refused":
      return {
        title: "Something doesn’t match.",
        text: `The voice server refused this page: ${connection.reason}.`,
        canRetry: true,
      };
  }
}
