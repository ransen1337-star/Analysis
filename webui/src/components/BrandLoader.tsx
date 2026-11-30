import { useEffect, useId, useRef, useState, type CSSProperties } from "react";
import { RESTART_MOTION, useRestart } from "../app/loading";
import { useApp } from "../app/context";
import mark from "../../../main/assets/branding/cortex-mark.svg?raw";
const shell = mark.match(/<path[^>]*d="([^"]+)"/)![1];
type Position = { left: number; top: number; width: number; height: number };
function origin(): Position {
  const word = document.querySelector<HTMLImageElement>(".brand-wordmark");
  const icon = document.querySelector<HTMLImageElement>(".brand-mark");
  const image = word && word.getBoundingClientRect().width ? word : icon;
  const rect = image?.getBoundingClientRect();
  if (!rect?.width) return { left: 24, top: 24, width: 32, height: 32 };
  if (image === word) {
    const scale = Math.min(rect.width / 505.67, rect.height / 216.08);
    const drawnHeight = 216.08 * scale;
    return {
      left: rect.left + (rect.width - 505.67 * scale) / 2,
      top: rect.top + (rect.height - drawnHeight) / 2,
      width: 216.08 * scale,
      height: drawnHeight,
    };
  }
  return {
    left: rect.left,
    top: rect.top,
    width: rect.width,
    height: rect.height,
  };
}
export function BrandLoader() {
  const active = useRestart();
  const { t, preferences } = useApp();
  const mask = useId();
  const [phase, setPhase] = useState("idle");
  const [position, setPosition] = useState<Position>(origin);
  const ring = useRef<SVGGElement>(null);
  const overlay = useRef<HTMLDivElement>(null);
  const running = useRef(false);
  const activeRef = useRef(active);
  const timers = useRef<ReturnType<typeof setTimeout>[]>([]);
  const animation = useRef<Animation | null>(null);
  const started = useRef(0);
  const home = useRef<Position>(position);
  activeRef.current = active;
  useEffect(() => {
    const reduced = !preferences.motion || matchMedia("(prefers-reduced-motion: reduce)").matches;

    const exitDuration = reduced ? 80 : RESTART_MOTION.baseMs;
    function later(callback: () => void, delay: number) {
      const id = setTimeout(callback, delay);
      timers.current.push(id);
    }
    function stopSpin() {
      const element = ring.current;
      if (!element || !animation.current) return;
      const transform = getComputedStyle(element).transform;
      const matrix = new DOMMatrixReadOnly(
        transform === "none" ? undefined : transform,
      );
      const angle =
        ((Math.atan2(matrix.b, matrix.a) * 180) / Math.PI + 360) % 360;
      animation.current.cancel();
      animation.current = element.animate(
        [{ transform: `rotate(${angle}deg)` }, { transform: "rotate(360deg)" }],
        {
          duration: exitDuration,
          easing: RESTART_MOTION.easing,
          fill: "forwards",
        },
      );
    }
    function finish() {
      if (activeRef.current) return;
      stopSpin();
      home.current = origin();
      setPhase("returning");
      setPosition(home.current);
      later(() => {
        if (!activeRef.current) {
          setPhase("idle");
          running.current = false;
          animation.current?.cancel();
          document.documentElement.classList.remove("brand-is-travelling");
        }
      }, exitDuration);
    }
    timers.current.forEach(clearTimeout);
    timers.current = [];
    if (active) {
      if (!running.current) {
        home.current = origin();
        setPosition(home.current);
        setPhase("departing");
        running.current = true;
        started.current = performance.now();
        document.documentElement.classList.add("brand-is-travelling");
        later(() => {
          setPosition({
            left: innerWidth / 2 - 36,
            top: innerHeight / 2 - 36,
            width: 72,
            height: 72,
          });
          setPhase("loading");
        }, 16);
      } else {
        setPosition({
          left: innerWidth / 2 - 36,
          top: innerHeight / 2 - 36,
          width: 72,
          height: 72,
        });
        setPhase("loading");
      }
      const element = ring.current;
      if (element && !reduced) {
        const transform = getComputedStyle(element).transform;
        animation.current?.cancel();
        const matrix = new DOMMatrixReadOnly(
          transform === "none" ? undefined : transform,
        );
        const angle =
          ((Math.atan2(matrix.b, matrix.a) * 180) / Math.PI + 360) % 360;
        animation.current = element.animate(
          [
            { transform: `rotate(${angle}deg)` },
            { transform: `rotate(${angle + 360}deg)` },
          ],
          {
            duration: RESTART_MOTION.spinMs,
            iterations: Infinity,
            easing: "linear",
          },
        );
      }
    } else if (running.current) {
      const remaining = Math.max(
        0,
        (reduced ? 80 : RESTART_MOTION.minimumMs) -
          (performance.now() - started.current),
      );
      if (remaining) {
        // Data can finish before the mark arrives; only the decoration completes its trip.
        setPosition({
          left: innerWidth / 2 - 36,
          top: innerHeight / 2 - 36,
          width: 72,
          height: 72,
        });
        setPhase("loading");
      }
      later(finish, remaining);
    }
    return () => {
      timers.current.forEach(clearTimeout);
    };
  }, [active, preferences.motion]);
  useEffect(() => {
    const surfaces = document.querySelectorAll<HTMLElement>(
      ".sidebar, .workspace",
    );
    surfaces.forEach((element) => {
      element.inert = phase !== "idle";
    });
    return () => {
      surfaces.forEach((element) => {
        element.inert = false;
      });
    };
  }, [phase]);
  useEffect(
    () => () => {
      animation.current?.cancel();
      document.documentElement.classList.remove("brand-is-travelling");
    },
    [],
  );
  return (
    <div
      ref={overlay}
      className="brand-transition"
      data-phase={phase}
      onWheel={(event) => {
        if (!preferences.motion || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
        const node = overlay.current;
        if (!node) return;
        const current = Number(node.dataset.depth || 0);
        const depth = Math.max(-150, Math.min(150, current + event.deltaY * .42));
        node.dataset.depth = String(depth);
        node.style.setProperty("--restart-depth", `${depth}px`);
      }}
      onPointerMove={(event) => {
        if (!preferences.motion || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
        const node = overlay.current;
        if (!node) return;
        const x = (event.clientX / innerWidth - .5) * 36;
        const y = (event.clientY / innerHeight - .5) * 24;
        node.style.setProperty("--restart-x", `${x}px`);
        node.style.setProperty("--restart-y", `${y}px`);
      }}
      aria-hidden={phase === "idle"}
      style={
        {
          "--restart-duration": `${RESTART_MOTION.baseMs}ms`,
          "--restart-ease": RESTART_MOTION.easing,
        } as CSSProperties
      }
    >
      <div className="brand-parallax-world" aria-hidden="true">
        <span className="brand-depth-word">CORTEX</span>
        <span className="brand-depth-orbit" />
        <span className="brand-depth-orbit brand-depth-orbit-small" />
        <span className="brand-depth-rule" />
      </div>
      <div className="brand-loader-mark" style={position}>
        <svg viewBox="0 0 216.08 216.08" aria-hidden="true">
          <defs>
            <mask id={mask}>
              <rect x="0" y="0" width="216.08" height="216.08" fill="white" />
              <ellipse
                className="brand-loader-hole"
                cx="106.33"
                cy="107.46"
                rx="64.89"
                ry="62.1"
                fill="black"
              />
            </mask>
          </defs>
          <g ref={ring} className="brand-loader-ring">
            <path d={shell} fill="#1658ff" mask={`url(#${mask})`} />
          </g>
          <ellipse
            className="brand-loader-dot"
            cx="106.33"
            cy="107.46"
            rx="29.08"
            ry="28.8"
            fill="#111827"
          />
        </svg>
      </div>
      <div className="brand-transition-caption" aria-hidden="true">
        <strong>{t("正在重启服务", "Restarting Cortex")}</strong>
        <span>{t("正在重新连接", "Reconnecting")}</span>
      </div>
      <span className="sr-only" role="status" aria-live="polite">
        {active ? t("正在加载", "Loading") : ""}
      </span>
    </div>
  );
}
