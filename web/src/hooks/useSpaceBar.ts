import { useEffect, useEffectEvent } from "react";

export function useSpaceBar(onPress: () => void, onRelease: () => void) {
  const handleKeyDown = useEffectEvent((event: KeyboardEvent) => {
    if (event.key !== " " || usesSpaceItself(event.target)) return;
    event.preventDefault(); // do not scroll the page
    if (!event.repeat) onPress(); // a held key repeats
  });

  const handleKeyUp = useEffectEvent((event: KeyboardEvent) => {
    if (event.key === " ") onRelease();
  });

  // In another window, we cannot see the key go up.
  const handleLeave = useEffectEvent(onRelease);

  useEffect(() => {
    const keyDown = (event: KeyboardEvent) => handleKeyDown(event);
    const keyUp = (event: KeyboardEvent) => handleKeyUp(event);
    const leave = () => handleLeave();
    window.addEventListener("keydown", keyDown);
    window.addEventListener("keyup", keyUp);
    window.addEventListener("blur", leave);
    return () => {
      window.removeEventListener("keydown", keyDown);
      window.removeEventListener("keyup", keyUp);
      window.removeEventListener("blur", leave);
    };
  }, []);
}

function usesSpaceItself(target: EventTarget | null) {
  if (!(target instanceof Element)) return false;
  return target.closest("button:not(.hold), summary, a, input") !== null;
}
