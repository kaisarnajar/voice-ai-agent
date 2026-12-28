import { formatSeconds, getSteps, getWait, type Marks } from "@/lib/timing";

type TimingChartProps = {
  marks: Marks;
  slowest: number;
};

export function TimingChart({ marks, slowest }: TimingChartProps) {
  const steps = getSteps(marks);
  const barWidth = `${(getWait(marks) / slowest) * 100}%`;
  const hasLineFirst = marks.answer_audio !== undefined;
  const isComplete = marks.end_noticed !== undefined;

  return (
    <details className="timing">
      <summary className="timing-total">
        {hasLineFirst ? "First line in " : "Ready in "}
        {!isComplete && "more than "}
        {formatSeconds(marks.first_audio)}
        {hasLineFirst && `, answer in ${formatSeconds(getWait(marks))}`}
      </summary>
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
    </details>
  );
}
