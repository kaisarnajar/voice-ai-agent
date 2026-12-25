import type { CSSProperties } from "react";
import type { Status } from "@/lib/connection";
import styles from "./Waveform.module.css";

// The height of each bar in percent. Together they look like a voice.
const BAR_HEIGHTS = [
  5, 11, 15, 17, 9, 34, 36, 54, 21, 34, 37, 72,
  61, 41, 36, 47, 89, 63, 61, 21, 72, 68, 89, 38,
  41, 49, 75, 72, 36, 36, 32, 68, 42, 39, 11, 31,
  28, 27, 11, 5, 5,
];

/** The row of bars. The CSS moves them in a different way for each status. */
export function Waveform({ status }: { status: Status }) {
  return (
    // aria-hidden: only decoration, so screen readers skip it.
    <div className={styles.wave} data-status={status} aria-hidden="true">
      {BAR_HEIGHTS.map((height, position) => {
        // The CSS uses these two values to draw and animate the bar.
        const style = { "--height": `${height}%`, "--position": position };
        return (
          <span
            key={position}
            className={styles.bar}
            style={style as CSSProperties}
          />
        );
      })}
    </div>
  );
}
