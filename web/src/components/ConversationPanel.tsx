import { Ideas } from "@/components/Ideas";
import { Turns } from "@/components/Turns";
import type { Turn } from "@/lib/turns";

type ConversationPanelProps = {
  turns: Turn[];
  liveText: string;
};

export function ConversationPanel({ turns, liveText }: ConversationPanelProps) {
  // The greeting is a turn without a question.
  const hasUserSpoken = liveText || turns.some((turn) => turn.question);

  return (
    <section className="conversation" aria-labelledby="conversation">
      <h2 id="conversation" className="conversation-heading">
        Conversation
      </h2>
      <Turns turns={turns} liveText={liveText} />
      {!hasUserSpoken && <Ideas />}
    </section>
  );
}
