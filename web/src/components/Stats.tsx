import { formatRoundTrip, type Speed } from "@/lib/stats";
import styles from "./Stats.module.css";

type StatsProps = {
  speed: Speed;
  roundTrip: number | null; // milliseconds
};

/** A small row of numbers about the connection. */
export function Stats({ speed, roundTrip }: StatsProps) {
  return (
    <dl className={styles.stats}>
      <div>
        <dt className={styles.name}>Frames / sec</dt>
        <dd className={styles.value}>{speed.framesPerSecond}</dd>
      </div>
      <div>
        <dt className={styles.name}>Bytes / sec</dt>
        <dd className={styles.value}>
          {speed.bytesPerSecond.toLocaleString("en")}
        </dd>
      </div>
      <div>
        <dt className={styles.name}>Round trip</dt>
        <dd className={styles.value}>{formatRoundTrip(roundTrip)}</dd>
      </div>
    </dl>
  );
}
