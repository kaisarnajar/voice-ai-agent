import { useEffect, useEffectEvent, useState } from "react";

const UPDATE_MS = 50;

/**
 * The loudness of the last moments, one number for each bar. The newest one is
 * on the right, and the others move to the left. All 0 when isLive is false.
 */
export function useLiveBars(
  barCount: number,
  isLive: boolean,
  readLoudness: () => number,
) {
  const [bars, setBars] = useState<number[]>(() => makeFlatBars(barCount));

  const addBar = useEffectEvent(() => {
    const newest = readLoudness();
    setBars((bars) => [...bars.slice(1), newest]);
  });

  useEffect(() => {
    if (!isLive) return;

    const timer = setInterval(() => addBar(), UPDATE_MS);
    return () => {
      clearInterval(timer);
      setBars(makeFlatBars(barCount));
    };
  }, [isLive, barCount]);

  return bars;
}

function makeFlatBars(count: number): number[] {
  return new Array(count).fill(0);
}
