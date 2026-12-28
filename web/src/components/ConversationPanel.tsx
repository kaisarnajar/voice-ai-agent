import { Ideas } from "@/components/Ideas";
import { Turns, type TurnsProps } from "@/components/Turns";

export function ConversationPanel(props: TurnsProps) {
  const { turns, liveText } = props;
  // The greeting is a turn without a question.
  const hasUserSpoken = liveText || turns.some((turn) => turn.question);

  return (
    <section className="conversation" aria-labelledby="conversation">
      <h2 id="conversation" className="conversation-heading">
        Conversation
      </h2>
      <Turns {...props} />
      {!hasUserSpoken && <Ideas />}
    </section>
  );
}
