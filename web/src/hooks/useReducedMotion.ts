import { useSyncExternalStore } from "react";

const SETTING = "(prefers-reduced-motion: reduce)";

export function useReducedMotion() {
  return useSyncExternalStore(watchSetting, readSetting, () => false);
}

function readSetting() {
  return window.matchMedia(SETTING).matches;
}

function watchSetting(onChange: () => void) {
  const setting = window.matchMedia(SETTING);
  setting.addEventListener("change", onChange);
  return () => setting.removeEventListener("change", onChange);
}
