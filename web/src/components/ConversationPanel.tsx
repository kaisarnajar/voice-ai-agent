import { Turns } from "@/components/Turns";
import type { Turn } from "@/lib/turns";

export function ConversationPanel({ turns }: { turns: Turn[] }) {
  return (
    <section className="conversation" aria-labelledby="conversation">
      <h2 id="conversation" className="conversation-heading">
        Conversation
      </h2>
      {turns.length === 0 ? (
        <p className="conversation-empty">
          What you say and what the agent answers will appear here.
        </p>
      ) : (
        <Turns turns={turns} />
      )}
    </section>
  );
}
