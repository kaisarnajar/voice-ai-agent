import { formatSeconds, getSteps, type Marks } from "@/lib/turns";

type TimingChartProps = {
  marks: Marks;
  slowest: number; // the slowest turn fills the whole width
};

/** One bar for one turn. A longer bar means a slower answer. */
export function TimingChart({ marks, slowest }: TimingChartProps) {
  const steps = getSteps(marks);
  const barWidth = `${(marks.first_audio / slowest) * 100}%`;

  return (
    <div className="timing">
      <p className="timing-total">Ready in {formatSeconds(marks.first_audio)}</p>
      {/* aria-hidden: the list below says the same in words. */}
      <div className="timing-bar" style={{ width: barWidth }} aria-hidden="true">
        {steps.map((step) => (
          <span
            key={step.name}
            className="timing-step"
            style={{ flexGrow: step.milliseconds }}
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
