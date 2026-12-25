import { formatRoundTrip, type Speed } from "@/lib/stats";

type StatsProps = {
  speed: Speed;
  roundTrip: number | null; // milliseconds
};

/** A small row of numbers about the connection. */
export function Stats({ speed, roundTrip }: StatsProps) {
  return (
    <dl className="stats">
      <div>
        <dt className="stats-name">Frames / sec</dt>
        <dd className="stats-value">{speed.framesPerSecond}</dd>
      </div>
      <div>
        <dt className="stats-name">Bytes / sec</dt>
        <dd className="stats-value">
          {speed.bytesPerSecond.toLocaleString("en")}
        </dd>
      </div>
      <div>
        <dt className="stats-name">Round trip</dt>
        <dd className="stats-value">{formatRoundTrip(roundTrip)}</dd>
      </div>
    </dl>
  );
}
