import { useEffect, useRef } from "react";
import { Bubble } from "@/components/Bubble";
import { TimingChart } from "@/components/TimingChart";
import { hasWords, type LiveText, type Turn } from "@/lib/turns";

type Props = {
  turns: Turn[];
  liveText: LiveText;
};

export function Turns({ turns, liveText }: Props) {
  const list = useRef<HTMLOListElement>(null);

  useEffect(() => {
    list.current?.scrollTo({ top: list.current.scrollHeight });
  }, [turns, liveText]);

  const waits = turns.map((turn) => turn.marks?.first_audio ?? 0);
  const slowest = Math.max(...waits);

  return (
    <ol ref={list} className="turn-list">
      {turns.map((turn) => (
        <li key={turn.id} className="turn">
          <Bubble speaker="You">{turn.question}</Bubble>
          {turn.answer && <Bubble speaker="Agent">{turn.answer}</Bubble>}
          {turn.marks && <TimingChart marks={turn.marks} slowest={slowest} />}
        </li>
      ))}
      {hasWords(liveText) && (
        <li className="turn">
          <Bubble speaker="You">
            {liveText.sure} <span className="guess">{liveText.guess}</span>
          </Bubble>
        </li>
      )}
    </ol>
  );
}
