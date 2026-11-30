import { Modal } from "@heroui/react";
import {
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
} from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useApp } from "../app/context";
import { stored, persist } from "../app/preferences";
import { Button } from "./ui";
import mark from "../../../main/assets/branding/cortex-mark.svg";
import ortex from "../../../main/assets/branding/cortex-ortex.svg";
type Step = {
  route: string;
  target: string;
  title: [string, string];
  text: [string, string];
};
export function Onboarding() {
  const { t, session, preferences } = useApp();
  const location = useLocation();
  const navigate = useNavigate();
  const [phase, setPhase] = useState<"closed" | "intro" | "tour">(() =>
    stored("cortex.intro", false) && stored("cortex.tour", "")
      ? "closed"
      : "intro",
  );
  const [progress, setProgress] = useState(() =>
    stored("cortex.intro", false) ? 1 : 0,
  );
  const [index, setIndex] = useState(0);
  const [rect, setRect] = useState<DOMRect | null>(null);
  const touch = useRef(0);
  const reduced =
    !preferences.motion ||
    matchMedia("(prefers-reduced-motion: reduce)").matches;
  const steps = useMemo(() => {
    const result: Step[] = [
      {
        route: "/",
        target: "navigation",
        title: ["导航", "Navigation"],
        text: [
          "在这里切换测试、编辑和设置。",
          "Switch between testing, editing and settings here.",
        ],
      },
    ];
    if (session?.permissions.test)
      result.push(
        {
          route: "/",
          target: "workbench-input",
          title: ["解析链接", "Analyze a link"],
          text: [
            "输入哔哩哔哩、抖音或 GitHub 的公开链接。",
            "Enter a public Bilibili, Douyin or GitHub link.",
          ],
        },
        {
          route: "/",
          target: "workbench-result",
          title: ["预览与下载", "Preview & download"],
          text: [
            "解析后可以查看数据，预览并下载卡片。",
            "View the parsed data, preview your card and download it.",
          ],
        },
      );
    if (session?.permissions.editor)
      result.push(
        {
          route: "/editor",
          target: "editor-layout",
          title: ["布局方案", "Layouts"],
          text: [
            "选择平台和方案。默认方案只读，复制后即可编辑。",
            "Choose a platform and layout. Duplicate the read-only default to edit.",
          ],
        },
        {
          route: "/editor",
          target: "editor-canvas",
          title: ["编辑画布", "Canvas"],
          text: [
            "拖动元素调整位置，靠近边缘和中心时自动吸附。Alt 暂停吸附，方向键微调。",
            "Drag elements to position them. Snap to edges and centers; hold Alt to bypass. Use arrow keys to nudge.",
          ],
        },
      );
    if (session?.authenticated)
      result.push(
        {
          route: "/editor",
          target: "editor-apply",
          title: ["保存并应用", "Save & apply"],
          text: [
            "保存方案并应用后，该平台后续生成的卡片都会使用此布局。",
            "Save and apply a layout to use it for future cards on this platform.",
          ],
        },
        {
          route: "/settings",
          target: "settings",
          title: ["设置", "Settings"],
          text: [
            "按分类调整渲染、性能、网络和外观。需要重启的修改会单独提示。",
            "Configure rendering, performance, network and appearance by category. Restart requirements are shown when needed.",
          ],
        },
        {
          route: "/keys",
          target: "api-management",
          title: ["API 与统计", "API & analytics"],
          text: [
            "管理访问密钥，并从导航查看调用统计和使用记录。",
            "Manage API keys and open analytics or usage history from navigation.",
          ],
        },
      );
    return result;
  }, [session]);
  const step = steps[index];
  function close(completed: boolean) {
    persist("cortex.intro", true);
    persist("cortex.tour", completed ? "completed" : "skipped");
    setPhase("closed");
  }
  function next() {
    if (index + 1 >= steps.length) close(true);
    else {
      setIndex(value => Math.min(value + 1, steps.length - 1));
    }
  }
  useEffect(() => {
    const replay = () => {
      persist("cortex.intro", false);
      setProgress(0);
      setIndex(0);
      setPhase("intro");
    };
    addEventListener("cortex:onboarding", replay);
    return () => removeEventListener("cortex:onboarding", replay);
  }, []);
  useEffect(() => {
    if (phase !== "intro" || !session) return;
    if (reduced || stored("cortex.intro", false)) {
      setProgress(1);
      return;
    }
    let frame = 0;
    const start = performance.now();
    const tick = (now: number) => {
      setProgress((previous) =>
        Math.max(previous, Math.min(1, Math.max(0, (now - start - 600) / 800))),
      );
      if (now - start < 1400) frame = requestAnimationFrame(tick);
      else persist("cortex.intro", true);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [phase, session, reduced]);
  useEffect(() => {
    if (phase === "tour" && step && location.pathname !== step.route)
      navigate(step.route);
  }, [phase, index, location.pathname, step, navigate]);
  useLayoutEffect(() => {
    if (phase !== "tour" || !step || location.pathname !== step.route) return;
    const measure = () => {
      const node = document.querySelector(`[data-tour="${step.target}"]`);
      let bounds = node?.getBoundingClientRect();
      if (bounds && (bounds.top > innerHeight - 40 || bounds.bottom < 0)) {
        node?.scrollIntoView({ block: "center", behavior: "instant" });
        bounds = node?.getBoundingClientRect();
      }
      if (bounds && bounds.width > 0 && bounds.height > 0) setRect(bounds);
    };
    const initial = document.querySelector(`[data-tour="${step.target}"]`);
    initial?.scrollIntoView({
      block: "center",
      inline: "nearest",
      behavior: "instant",
    });
    measure();
    const observer = new MutationObserver(measure);
    observer.observe(document.getElementById("root")!, {
      childList: true,
      subtree: true,
    });
    const resize = new ResizeObserver(measure);
    resize.observe(document.body);
    addEventListener("resize", measure);
    addEventListener("scroll", measure, true);
    let tracking = 0;
    const started = performance.now();
    const track = () => {
      measure();
      if (performance.now() - started < 400)
        tracking = requestAnimationFrame(track);
    };
    tracking = requestAnimationFrame(track);
    const timer = setTimeout(() => {
      const node = document.querySelector(`[data-tour="${step.target}"]`);
      if (!node || node.getBoundingClientRect().width === 0) next();
    }, 6000);
    return () => {
      observer.disconnect();
      resize.disconnect();
      removeEventListener("resize", measure);
      removeEventListener("scroll", measure, true);
      clearTimeout(timer);
      cancelAnimationFrame(tracking);
    };
  }, [phase, index, location.pathname, step]);
  if (phase === "closed" || !session) return null;
  const startTour = () => {
    persist("cortex.intro", true);
    setIndex(0);
    setPhase("tour");
  };
  if (phase === "intro")
    return (
      <Modal.Backdrop isOpen isDismissable={false} className="intro-backdrop">
        <Modal.Container>
          <Modal.Dialog
            className="intro-dialog"
            aria-label={t("欢迎使用 Cortex", "Welcome to Cortex")}
          >
            <Button
              className="intro-skip"
              variant="tertiary"
              onPress={() => close(false)}
            >
              {t("跳过", "Skip")}
            </Button>
            <div
              className="intro-scene"
              onWheel={(event) =>
                setProgress((value) =>
                  Math.min(
                    1,
                    Math.max(0, value + Math.abs(event.deltaY) / 800),
                  ),
                )
              }
              onTouchStart={(event) => {
                touch.current = event.touches[0].clientY;
              }}
              onTouchMove={(event) => {
                setProgress((value) =>
                  Math.min(
                    1,
                    value +
                      Math.abs(event.touches[0].clientY - touch.current) / 500,
                  ),
                );
                touch.current = event.touches[0].clientY;
              }}
              style={{ "--intro-progress": progress } as CSSProperties}
            >
              <div className="intro-lockup">
                <img className="intro-ortex" src={ortex} alt="ortex" />
                <img className="intro-c" src={mark} alt="C" />
              </div>
            </div>
            <div className="intro-choice">
              <p>
                {t(
                  "从链接开始，制作分享卡片。",
                  "Turn a link into a share card.",
                )}
              </p>
              <div className="row">
                <Button onPress={startTour}>
                  {t("开始教程", "Start tour")}
                </Button>
              </div>
            </div>
          </Modal.Dialog>
        </Modal.Container>
      </Modal.Backdrop>
    );
  const padding = 8;
  const x = Math.max(8, (rect?.left || 8) - padding),
    y = Math.max(8, (rect?.top || 8) - padding);
  const width = Math.min(innerWidth - x - 8, (rect?.width || 0) + padding * 2),
    height = Math.min(innerHeight - y - 8, (rect?.height || 0) + padding * 2);
  const cardTop =
    y + height + 220 < innerHeight ? y + height + 18 : Math.max(16, y - 230);
  return (
    <Modal.Backdrop
      isOpen
      isDismissable={false}
      className="tour-backdrop"
      onClick={(event) => {
        if (!(event.target as Element).closest(".tour-card,.tour-target"))
          next();
      }}
    >
      <Modal.Container className="tour-container">
        <Modal.Dialog
          className="tour-dialog"
          aria-label={t("新手教程", "Getting started")}
        >
          <div
            onKeyDown={(event) => {
              if (event.key === "Escape") {
                event.preventDefault();
                close(false);
              }
              if (event.key === "ArrowRight") {
                event.preventDefault();
                next();
              }
              if (event.key === "ArrowLeft" && index > 0) {
                event.preventDefault();
                setIndex(index - 1);
              }
            }}
          >
            <svg className="tour-shade" aria-hidden="true">
              <defs>
                <mask id="tour-spotlight">
                  <rect width="100%" height="100%" fill="white" />
                  <rect
                    className="tour-hole"
                    rx="10"
                    style={{ x, y, width, height } as CSSProperties}
                    fill="black"
                  />
                </mask>
              </defs>
              <rect width="100%" height="100%" mask="url(#tour-spotlight)" />
            </svg>
            {rect && (
              <div
                className="tour-target"
                style={{ left: x, top: y, width, height }}
                onClick={(event) => event.stopPropagation()}
              />
            )}
            <div
              className="tour-card panel"
              style={{
                top: Math.min(cardTop, innerHeight - 240),
                left: Math.max(16, Math.min(x, innerWidth - 376)),
              }}
              onClick={(event) => event.stopPropagation()}
            >
              <div key={index} className="tour-copy">
                <span>
                  {index + 1} / {steps.length}
                </span>
                <h2>{step ? t(...step.title) : t("正在准备", "Preparing")}</h2>
                <p>{step && t(...step.text)}</p>
              </div>
              <div className="row">
                <Button variant="tertiary" onPress={() => close(false)}>
                  {t("跳过", "Skip")}
                </Button>
                {index > 0 && <Button
                  variant="tertiary"
                  onPress={() => {
                    setIndex(index - 1);
                  }}
                >
                  {t("上一步", "Back")}
                </Button>}
                <Button onPress={next} isDisabled={!rect}>
                  {index === steps.length - 1
                    ? t("完成", "Finish")
                    : t("下一步", "Next")}
                </Button>
              </div>
            </div>
          </div>
        </Modal.Dialog>
      </Modal.Container>
    </Modal.Backdrop>
  );
}
