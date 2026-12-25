import type { KeyboardEvent, PointerEvent } from "react";
import styles from "./Button.module.css";

type TalkButtonProps = {
  isBusy: boolean; // the agent is thinking, so we cannot ask now
  onPress: () => void;
  onRelease: () => void;
};

/** Hold it with the mouse, a finger, or the space bar while you speak. */
export function TalkButton({ isBusy, onPress, onRelease }: TalkButtonProps) {
  function handlePointerDown(event: PointerEvent<HTMLButtonElement>) {
    if (isBusy || event.button !== 0) return; // 0 is the main mouse button
    // From now on the button hears the release, even if it happens outside.
    event.currentTarget.setPointerCapture(event.pointerId);
    onPress();
  }

  function handleKeyDown(event: KeyboardEvent) {
    if (event.key !== " ") return;
    event.preventDefault(); // do not scroll the page
    // A held key repeats. Only the first one counts.
    if (!isBusy && !event.repeat) onPress();
  }

  function handleKeyUp(event: KeyboardEvent) {
    if (event.key === " ") onRelease();
  }

  return (
    <button
      type="button"
      className={`${styles.button} ${styles.hold}`}
      aria-disabled={isBusy}
      onPointerDown={handlePointerDown}
      onLostPointerCapture={onRelease}
      onKeyDown={handleKeyDown}
      onKeyUp={handleKeyUp}
      onBlur={onRelease}
      onContextMenu={(event) => event.preventDefault()} // a long press opens it
    >
      Hold to talk
    </button>
  );
}
