import { Turns } from "@/components/Turns";
import { hasWords, type LiveText, type Turn } from "@/lib/turns";

type Props = {
  turns: Turn[];
  liveText: LiveText;
};

export function ConversationPanel({ turns, liveText }: Props) {
  const isEmpty = turns.length === 0 && !hasWords(liveText);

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
