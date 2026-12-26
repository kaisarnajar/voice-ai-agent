import type { PointerEvent } from "react";
import { useSpaceBar } from "@/hooks/useSpaceBar";

type TalkButtonProps = {
  isBusy: boolean;
  onPress: () => void;
  onRelease: () => void;
};

export function TalkButton({ isBusy, onPress, onRelease }: TalkButtonProps) {
  function press() {
    if (!isBusy) onPress();
  }

  useSpaceBar(press, onRelease);

  function handlePointerDown(event: PointerEvent<HTMLButtonElement>) {
    if (event.button !== 0) return; // only the main mouse button
    // Now the button hears the release, even if it happens outside.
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
