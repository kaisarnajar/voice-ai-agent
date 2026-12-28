import { useEffect, useRef } from "react";
import { Bubble } from "@/components/Bubble";
import { Button } from "@/components/Button";
import { TimingChart } from "@/components/TimingChart";
import { getWait } from "@/lib/timing";
import type { Turn } from "@/lib/turns";

const NEAR_END = 40; // pixels

export type TurnsProps = {
  turns: Turn[];
  liveText: string;
  needsYes: boolean; // the agent has asked before an action
  onAnswer: (text: string) => void;
};

export function Turns({ turns, liveText, needsYes, onAnswer }: TurnsProps) {
  const list = useRef<HTMLOListElement>(null);
  const isAtEnd = useRef(true); // false while the user reads older turns

  function noteScroll() {
    const { scrollTop, scrollHeight, clientHeight } = list.current!;
    isAtEnd.current = scrollHeight - scrollTop - clientHeight < NEAR_END;
  }

  useEffect(() => {
    if (!isAtEnd.current) return;
    list.current?.scrollTo({ top: list.current.scrollHeight });
  }, [turns, liveText, needsYes]);

  const waits = turns.map((turn) => (turn.marks ? getWait(turn.marks) : 0));
  const slowest = Math.max(...waits);

  return (
    <ol ref={list} className="turn-list" onScroll={noteScroll}>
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
      {needsYes && (
        <li className="answer-buttons">
          <Button onClick={() => onAnswer("Yes.")}>Yes</Button>
          <Button onClick={() => onAnswer("No.")} isQuiet>
            No
          </Button>
        </li>
      )}
    </ol>
  );
}
