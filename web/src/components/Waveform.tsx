import type { CSSProperties } from "react";
import type { Status } from "@/lib/connection";
import styles from "./Waveform.module.css";

const BARS = 41;

/** Bar height from 0 to 1: a voice-like shape, low at both ends. */
function height(i: number) {
  const x = i / (BARS - 1);
  const envelope = Math.sin(Math.PI * x) ** 0.8;
  const ripple = 0.6 + 0.25 * Math.sin(i * 1.25) + 0.15 * Math.sin(i * 2.9);
  return Math.max(0.05, envelope * ripple);
}

const bars = Array.from({ length: BARS }, (_, i) => height(i).toFixed(3));

/** Decoration only: the text next to it says the same thing. */
export function Waveform({ status }: { status: Status }) {
  return (
    <div className={styles.wave} data-status={status} aria-hidden="true">
      {bars.map((h, i) => (
        <i key={i} style={{ "--h": h, "--i": i } as CSSProperties} />
      ))}
    </div>
  );
}
