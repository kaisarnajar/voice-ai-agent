import { formatSeconds, getSteps, type Marks } from "@/lib/turns";

type TimingChartProps = {
  marks: Marks;
  slowest: number;
};

export function TimingChart({ marks, slowest }: TimingChartProps) {
  const steps = getSteps(marks);
  const barWidth = `${(marks.first_audio / slowest) * 100}%`;

  const isComplete = marks.end_noticed !== undefined;

  return (
    <div className="timing">
      <p className="timing-total">
        Ready in {!isComplete && "more than "}
        {formatSeconds(marks.first_audio)}
      </p>
      <div className="timing-bar" style={{ width: barWidth }} aria-hidden="true">
        {steps.map((step) => (
          <span
            key={step.name}
            className="timing-step"
            style={{ flexGrow: step.milliseconds ?? 0 }}
          />
        ))}
      </div>
      <ul className="timing-legend">
        {steps.map((step) => (
          <li key={step.name} className="timing-label">
            {step.name} <strong>{formatSeconds(step.milliseconds)}</strong>
          </li>
        ))}
      </ul>
    </div>
  );
}
