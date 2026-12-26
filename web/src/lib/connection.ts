export type Status = "connecting" | "connected" | "offline" | "refused";

type StatusInfo = {
  label: string;
  title: string;
  text: string;
  canRetry: boolean;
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
    text: "Press Start and allow your microphone.",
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
