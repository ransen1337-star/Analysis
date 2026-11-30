import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type RefObject,
} from "react";
import { useApp } from "./context";
export const motionTiming = {
  page: 240,
  selection: 220,
  easing: "cubic-bezier(.22,1,.36,1)",
};
export function useReducedMotion() {
  const { preferences } = useApp();
  const [system, setSystem] = useState(
    () => matchMedia("(prefers-reduced-motion: reduce)").matches,
  );
  useEffect(() => {
    const query = matchMedia("(prefers-reduced-motion: reduce)");
    const changed = () => setSystem(query.matches);
    query.addEventListener("change", changed);
    return () => query.removeEventListener("change", changed);
  }, []);
  return system || !preferences.motion;
}
export function usePageMotion(
  ref: RefObject<HTMLElement | null>,
  index: number,
  identity: string,
) {
  const reduced = useReducedMotion();
  const prior = useRef({ index, identity });
  useLayoutEffect(() => {
    const old = prior.current;
    prior.current = { index, identity };
    const node = ref.current;
    if (!node || old.identity === identity) return;
    const previous = node.getAnimations()[0];
    const current = previous ? getComputedStyle(node) : null;
    const startOpacity = current?.opacity || "0";
    const startTransform = current?.transform;
    node.getAnimations().forEach(item => item.cancel());
    if (reduced) return;
    const direction = index < old.index ? -1 : 1;
    let entering: Animation | undefined;
    let frame = 0;
    let observer: MutationObserver | undefined;
    const enter = () => {
      if (node.querySelector(".loading-state")) return;
      observer?.disconnect();
      entering = node.animate([
        { opacity: startOpacity, transform: startTransform && startTransform !== "none"
          ? startTransform : `translateY(${direction * 10}px)` },
        { opacity: 1, transform: "translateY(0)" },
      ], { duration: motionTiming.page, easing: motionTiming.easing });
    };
    observer = new MutationObserver(() => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(enter);
    });
    observer.observe(node, { childList: true, subtree: true });
    enter();
    return () => {
      observer?.disconnect();
      cancelAnimationFrame(frame);
      // Preserve interrupted visual state until the next layout effect.
      if (!node.isConnected) entering?.cancel();
    };
  }, [identity, index, reduced, ref]);
}
