import { useEffect, useRef } from "react";
import { Bubble } from "@/components/Bubble";
import { TimingChart } from "@/components/TimingChart";
import { getWait } from "@/lib/timing";
import type { Turn } from "@/lib/turns";

type TurnsProps = {
  turns: Turn[];
  liveText: string;
};

export function Turns({ turns, liveText }: TurnsProps) {
  const list = useRef<HTMLOListElement>(null);

  useEffect(() => {
    list.current?.scrollTo({ top: list.current.scrollHeight });
  }, [turns, liveText]);

  const waits = turns.map((turn) => (turn.marks ? getWait(turn.marks) : 0));
  const slowest = Math.max(...waits);

  return (
    <ol ref={list} className="turn-list">
      {turns.map((turn) => (
        <li key={turn.id} className="turn">
          {turn.question && <Bubble speaker="You">{turn.question}</Bubble>}
          {turn.answer && <Bubble speaker="Agent">{turn.answer}</Bubble>}
          {turn.question && turn.marks && (
            <TimingChart marks={turn.marks} slowest={slowest} />
          )}
        </li>
      ))}
      {liveText && (
        <li className="turn">
          <Bubble speaker="You">{liveText}</Bubble>
        </li>
      )}
    </ol>
  );
}
