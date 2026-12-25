// The messages we exchange with the voice server.

/** The audio format we will send. The server refuses anything else. */
export const HELLO = {
  type: "hello",
  version: 1,
  encoding: "pcm16",
  sample_rate: 16000,
  channels: 1,
} as const;

export type ServerMessage =
  | { type: "ready"; version: number }
  | { type: "pong"; t: number }
  | { type: "error"; message: string };

/** The voice server runs on port 8000 of the same machine as this page. */
export function socketUrl(page: { protocol: string; hostname: string }) {
  const scheme = page.protocol === "https:" ? "wss:" : "ws:";
  return `${scheme}//${page.hostname}:8000/ws`;
}
