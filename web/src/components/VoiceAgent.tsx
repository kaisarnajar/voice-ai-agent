"use client"; // this part runs in the browser, because it opens a connection

import { ConversationPanel } from "@/components/ConversationPanel";
import { VoiceStage } from "@/components/VoiceStage";
import { useVoiceSocket } from "@/hooks/useVoiceSocket";

/** Both halves of the page. They share one connection to the server. */
export function VoiceAgent() {
  const voice = useVoiceSocket();

  return (
    <>
      <VoiceStage voice={voice} />
      <ConversationPanel turns={voice.turns} />
    </>
  );
}
