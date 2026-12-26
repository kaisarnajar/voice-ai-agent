import type { ReactNode } from "react";

type BubbleProps = {
  speaker: "You" | "Agent";
  children: ReactNode;
};

export function Bubble({ speaker, children }: BubbleProps) {
  return (
    <div className={speaker === "You" ? "bubble user" : "bubble agent"}>
      <p className="bubble-speaker">{speaker}</p>
      <p>{children}</p>
    </div>
  );
}
