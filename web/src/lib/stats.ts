// The numbers that show how well sound travels to the server.

/** How much sound the server has received since we connected. */
export type Totals = {
  frames: number;
  bytes: number;
};

export type Speed = {
  framesPerSecond: number;
  bytesPerSecond: number;
};

export const NO_SOUND: Speed = { framesPerSecond: 0, bytesPerSecond: 0 };

/**
 * The server sends its totals once per second. So the difference between
 * two totals is what arrived in one second.
 */
export function calculateSpeed(previous: Totals, current: Totals): Speed {
  return {
    framesPerSecond: current.frames - previous.frames,
    bytesPerSecond: current.bytes - previous.bytes,
  };
}

/** null means that we have not measured it yet. */
export function formatRoundTrip(milliseconds: number | null) {
  if (milliseconds === null) return "–";
  if (milliseconds < 1) return "< 1 ms";
  return `${Math.round(milliseconds)} ms`;
}
