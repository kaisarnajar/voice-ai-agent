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

  const waits = turns.map((turn) => turn.marks?.first_audio ?? 0);
  const slowest = Math.max(...waits);

  return (
    <ol ref={list} className="turn-list">
      {turns.map((turn) => (
        <li key={turn.id} className="turn">
          {/* React shows this as plain text, so HTML in it cannot run. */}
          <div className="bubble user">
            <p className="bubble-speaker">You</p>
            <p>{turn.question}</p>
          </div>
          {turn.answer && (
            <div className="bubble agent">
              <p className="bubble-speaker">Agent</p>
              <p>{turn.answer}</p>
            </div>
          )}
          {turn.marks && <TimingChart marks={turn.marks} slowest={slowest} />}
        </li>
      ))}
    </ol>
  );
}
