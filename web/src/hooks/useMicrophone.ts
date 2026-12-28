import { useEffect, useRef, useState } from "react";
import { Microphone } from "@/lib/microphone";
import type { AudioFrame } from "@/lib/protocol";

export type MicrophoneState = "off" | "starting" | "on" | "failed";

export type MicrophoneControl = ReturnType<typeof useMicrophone>;

type MicrophoneEvents = {
  onStart: () => void;
  onFrame: (frame: AudioFrame) => void;
  onMute: (isMuted: boolean) => void;
  onLost: () => void;
};

export function useMicrophone(
  isAllowed: boolean,
  { onStart, onFrame, onMute, onLost }: MicrophoneEvents,
) {
  const [state, setState] = useState<MicrophoneState>("off");
  const [errorName, setErrorName] = useState("");
  const [isMuted, setIsMuted] = useState(false);
  const currentMicrophone = useRef<Microphone | null>(null);

  useEffect(() => {
    if (!isAllowed) return;

    // Runs when the call or the connection ends, or the page closes.
    return () => {
      currentMicrophone.current?.stop();
      setState("off");
    };
  }, [isAllowed]);

  async function start() {
    const microphone = new Microphone();
    currentMicrophone.current = microphone;
    setState("starting");
    setIsMuted(false);

    function fail(name: string) {
      microphone.stop();
      setErrorName(name);
      setState("failed");
    }

    try {
      await microphone.start({
        onFrame,
        onLost: () => {
          onLost();
          fail("MicrophoneLost");
        },
      });
      if (!microphone.isStopped) {
        onStart();
        setState("on");
      }
    } catch (error) {
      console.warn("The microphone did not start:", error);
      if (!microphone.isStopped) {
        fail(error instanceof Error ? error.name : "");
      }
    }
  }

  function stop() {
    currentMicrophone.current?.stop();
    setState("off");
  }

  function toggleMute() {
    currentMicrophone.current?.mute(!isMuted);
    setIsMuted(!isMuted);
    onMute(!isMuted);
  }

  function readLoudness() {
    return currentMicrophone.current?.readLoudness() ?? 0;
  }

  return { state, errorName, isMuted, start, stop, toggleMute, readLoudness };
}
