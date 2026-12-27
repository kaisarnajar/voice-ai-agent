import { Turns } from "@/components/Turns";
import type { Turn } from "@/lib/turns";

type ConversationPanelProps = {
  turns: Turn[];
  liveText: string;
};

export function ConversationPanel({ turns, liveText }: ConversationPanelProps) {
  const isEmpty = turns.length === 0 && !liveText;

  return (
    <section className="conversation" aria-labelledby="conversation">
      <h2 id="conversation" className="conversation-heading">
        Conversation
      </h2>
      {isEmpty ? (
        <p className="conversation-empty">
          What you say and what the agent answers will appear here.
        </p>
      ) : (
        <Turns turns={turns} liveText={liveText} />
      )}
    </section>
  );
}
