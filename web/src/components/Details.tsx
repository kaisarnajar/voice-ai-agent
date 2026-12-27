import { formatRoundTrip, type Speed } from "@/lib/stats";

type DetailsProps = {
  speed: Speed;
  roundTrip: number | null;
};

export function Details({ speed, roundTrip }: DetailsProps) {
  return (
    <details className="details">
      <summary>Details</summary>
      <dl className="details-list">
        <Detail name="Frames / sec" value={speed.framesPerSecond} />
        <Detail
          name="Bytes / sec"
          value={speed.bytesPerSecond.toLocaleString("en")}
        />
        <Detail name="Round trip" value={formatRoundTrip(roundTrip)} />
      </dl>
    </details>
  );
}

function Detail({ name, value }: { name: string; value: string | number }) {
  return (
    <div>
      <dt className="details-name">{name}</dt>
      <dd className="details-value">{value}</dd>
    </div>
  );
}
