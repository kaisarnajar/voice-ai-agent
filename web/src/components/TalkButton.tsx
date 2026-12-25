import type { PointerEvent } from "react";
import { useSpaceBar } from "@/hooks/useSpaceBar";

type TalkButtonProps = {
  isBusy: boolean; // the agent is thinking, so we cannot ask now
  onPress: () => void;
  onRelease: () => void;
};

/** Hold it with the mouse or a finger, or hold the space bar, while you speak. */
export function TalkButton({ isBusy, onPress, onRelease }: TalkButtonProps) {
  function press() {
    if (!isBusy) onPress();
  }

  useSpaceBar(press, onRelease);

  function handlePointerDown(event: PointerEvent<HTMLButtonElement>) {
    if (event.button !== 0) return; // 0 is the main mouse button
    // From now on the button hears the release, even if it happens outside.
    event.currentTarget.setPointerCapture(event.pointerId);
    press();
  }

  return (
    <button
      type="button"
      className="hold"
      aria-disabled={isBusy}
      onPointerDown={handlePointerDown}
      onLostPointerCapture={onRelease}
      onContextMenu={(event) => event.preventDefault()} // a long press opens it
    >
      Hold to talk
    </button>
  );
}
