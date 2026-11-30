import { useEffect, useRef, type RefObject } from "react";
import { useReducedMotion, motionTiming } from "../app/motion";

export function SelectionIndicator({ container, active }: {
  container: RefObject<HTMLElement | null>;
  active: string;
}) {
  const indicator = useRef<HTMLSpanElement>(null);
  const placed = useRef(false);
  const reduced = useReducedMotion();
  useEffect(() => {
    const menu = container.current, layer = indicator.current;
    if (!menu || !layer) return;
    let animation: Animation | undefined;
    const position = (animate: boolean) => {
      const selected = menu.querySelector<HTMLElement>(
        '[aria-current="page"], [aria-pressed="true"]',
      );
      if (!selected) return;
      const origin = menu.getBoundingClientRect();
      const before = layer.getBoundingClientRect();
      const box = selected.getBoundingClientRect();
      const left = box.left - origin.left + menu.scrollLeft - menu.clientLeft;
      const top = box.top - origin.top + menu.scrollTop - menu.clientTop;
      if (!animate && Math.abs(parseFloat(layer.style.left) - left) < .5 &&
          Math.abs(parseFloat(layer.style.top) - top) < .5 &&
          Math.abs(parseFloat(layer.style.width) - box.width) < .5 &&
          Math.abs(parseFloat(layer.style.height) - box.height) < .5) return;
      // Read the current visual position before interrupting a transition.
      const dx = before.left - box.left, dy = before.top - box.top;
      layer.getAnimations().forEach(item => item.cancel());
      Object.assign(layer.style, {
        left: `${box.left - origin.left + menu.scrollLeft - menu.clientLeft}px`,
        top: `${box.top - origin.top + menu.scrollTop - menu.clientTop}px`,
        width: `${box.width}px`, height: `${box.height}px`, opacity: "1",
      });
      if (animate && placed.current && !reduced) {
        animation = layer.animate([
          { transform: `translate(${dx}px, ${dy}px) scale(${before.width / box.width}, ${before.height / box.height})` },
          { transform: "translate(0, 0) scale(1, 1)" },
        ], { duration: motionTiming.selection, easing: motionTiming.easing });
      }
      placed.current = true;
    };
    position(true);
    const observer = new ResizeObserver(() => position(false));
    observer.observe(menu);
    const adjust = () => position(false);
    menu.addEventListener("scroll", adjust, { passive: true });
    return () => {
      observer.disconnect();
      menu.removeEventListener("scroll", adjust);
      // The next layout effect reads the in-flight position before cancelling it.
      if (!menu.isConnected) animation?.cancel();
    };
  }, [active, reduced, container]);
  return <span aria-hidden="true" ref={indicator} className="selection-indicator" />;
}
