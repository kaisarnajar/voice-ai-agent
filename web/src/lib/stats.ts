export type Totals = {
  frames: number;
  bytes: number;
};

export type Speed = {
  framesPerSecond: number;
  bytesPerSecond: number;
};

export const NO_SOUND: Speed = { framesPerSecond: 0, bytesPerSecond: 0 };

// The totals come once per second.
export function calculateSpeed(previous: Totals, current: Totals): Speed {
  return {
    framesPerSecond: current.frames - previous.frames,
    bytesPerSecond: current.bytes - previous.bytes,
  };
}

export function formatRoundTrip(milliseconds: number | null) {
  if (milliseconds === null) return "–";
  if (milliseconds < 1) return "< 1 ms";
  return `${Math.round(milliseconds)} ms`;
}
