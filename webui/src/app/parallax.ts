import { useApp } from "./context";
import { useEffect } from "react";
export function useParallax(route: string) {
  const { preferences } = useApp();
  useEffect(() => {
    const reduced = matchMedia("(prefers-reduced-motion: reduce)");
    let frame = 0;
    const update = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        const scroll = window.scrollY;
        document.documentElement.style.setProperty(
          "--ambient-shift",
          `${reduced.matches || !preferences.motion ? 0 : Math.min(scroll * 0.12, 45)}px`,
        );
        document.documentElement.style.setProperty(
          "--preview-shift",
          `${reduced.matches || !preferences.motion ? 0 : Math.min(scroll * 0.025, 6)}px`,
        );
      });
    };
    window.addEventListener("scroll", update, { passive: true });
    reduced.addEventListener("change", update);
    update();
    return () => {
      window.removeEventListener("scroll", update);
      reduced.removeEventListener("change", update);
      cancelAnimationFrame(frame);
    };
  }, [route, preferences.motion]);
}
