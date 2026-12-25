import type { CSSProperties } from "react";
import { useLiveBars } from "@/hooks/useLiveBars";

// The height of each bar in percent. Together they look like a voice.
const BAR_HEIGHTS = [
  5, 11, 15, 17, 9, 34, 36, 54, 21, 34, 37, 72,
  61, 41, 36, 47, 89, 63, 61, 21, 72, 68, 89, 38,
  41, 49, 75, 72, 36, 36, 32, 68, 42, 39, 11, 31,
  28, 27, 11, 5, 5,
];

const LOWEST_BAR = 4; // percent, so silence is still a visible line

/** How the bars move. The CSS has one style for each. */
export type WaveMood = "calm" | "waiting" | "live" | "off";

type WaveformProps = {
  mood: WaveMood;
  readLoudness: () => number; // used when the mood is "live"
};

/** The row of bars. When it is live, it draws the real voice. */
export function Waveform({ mood, readLoudness }: WaveformProps) {
  const isLive = mood === "live";
  const liveBars = useLiveBars(BAR_HEIGHTS.length, isLive, readLoudness);

  return (
    // aria-hidden: only decoration, so screen readers skip it.
    <div className="wave" data-mood={mood} aria-hidden="true">
      {BAR_HEIGHTS.map((calmHeight, position) => {
        const liveHeight = Math.max(LOWEST_BAR, liveBars[position] * 100);
        const height = isLive ? liveHeight : calmHeight;
        // The CSS uses these two values to draw and animate the bar.
        const style = { "--height": `${height}%`, "--position": position };
        return (
          <span
            key={position}
            className="wave-bar"
            style={style as CSSProperties}
          />
        );
      })}
    </div>
  );
}
