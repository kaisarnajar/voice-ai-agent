import { useEffect, useRef } from "react";
import { TimingChart } from "@/components/TimingChart";
import type { Turn } from "@/lib/turns";

/** Everything said so far, with the newest turn at the bottom. */
export function Turns({ turns }: { turns: Turn[] }) {
  const list = useRef<HTMLOListElement>(null);

  // Scroll to the newest turn whenever something is added.
  useEffect(() => {
    list.current?.scrollTo({ top: list.current.scrollHeight });
  }, [turns]);

  const totals = turns.map((turn) => turn.marks?.tts_done ?? 0);
  const slowest = Math.max(...totals);

  return (
    <ol ref={list} className="turn-list">
      {turns.map((turn) => (
        <li key={turn.id} className="turn">
          {/* React shows this as plain text, so HTML in it cannot run. */}
          <p className="turn-speaker">You</p>
          <p className="turn-question">{turn.question}</p>
          <p className="turn-speaker">Agent</p>
          <p>{turn.answer}</p>
          {turn.marks && <TimingChart marks={turn.marks} slowest={slowest} />}
        </li>
      ))}
    </ol>
  );
}
