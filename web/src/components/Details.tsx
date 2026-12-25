import { formatRoundTrip, type Speed } from "@/lib/stats";

type DetailsProps = {
  speed: Speed;
  roundTrip: number | null; // milliseconds
};

/** Numbers about the connection. They stay hidden until you open them. */
export function Details({ speed, roundTrip }: DetailsProps) {
  return (
    <details className="details">
      <summary>Details</summary>
      <dl className="details-list">
        <div>
          <dt className="details-name">Frames / sec</dt>
          <dd className="details-value">{speed.framesPerSecond}</dd>
        </div>
        <div>
          <dt className="details-name">Bytes / sec</dt>
          <dd className="details-value">
            {speed.bytesPerSecond.toLocaleString("en")}
          </dd>
        </div>
        <div>
          <dt className="details-name">Round trip</dt>
          <dd className="details-value">{formatRoundTrip(roundTrip)}</dd>
        </div>
      </dl>
    </details>
  );
}
