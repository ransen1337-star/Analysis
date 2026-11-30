import { useSyncExternalStore } from "react";
const tasks = new Set<symbol>();
const listeners = new Set<() => void>();
function emit() {
  for (const listener of listeners) listener();
}
export function beginRestart() {
  const id = Symbol();
  tasks.add(id);
  emit();
  return () => {
    if (tasks.delete(id)) emit();
  };
}
export function useRestart() {
  return useSyncExternalStore(
    (listener) => {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
    () => tasks.size > 0,
    () => false,
  );
}

export const RESTART_MOTION = {
  baseMs: 600,
  minimumMs: 1200,
  spinMs: 1400,
  easing: "cubic-bezier(.22,.8,.22,1)",
} as const;
