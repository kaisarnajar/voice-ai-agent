// The states of our connection to the voice server, and the words for each.

export type Status = "connecting" | "connected" | "offline" | "refused";

type StatusInfo = {
  label: string; // the short word in the top corner
  title: string; // the big text
  text: string; // the explanation below it
  canRetry: boolean; // show the "Try again" button?
};

export const STATUS_INFO: Record<Status, StatusInfo> = {
  connecting: {
    label: "Connecting",
    title: "One moment…",
    text: "Connecting to the voice server.",
    canRetry: false,
  },
  connected: {
    label: "Connected",
    title: "Hello there.",
    text: "The voice server is ready. Talking is not available yet.",
    canRetry: false,
  },
  offline: {
    label: "Offline",
    title: "No connection.",
    text: "The voice server is not answering. Check that it is running, then try again.",
    canRetry: true,
  },
  refused: {
    label: "Refused",
    title: "Something doesn’t match.",
    text: "The voice server refused this page.",
    canRetry: true,
  },
};
