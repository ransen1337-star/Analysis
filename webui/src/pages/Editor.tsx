import { usePageMotion } from "../app/motion";
import { Modal } from "@heroui/react";
import {
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type PointerEvent,
} from "react";
import {
  Copy,
  LockKeyhole,
  Move,
  RotateCcw,
  Save,
  SlidersHorizontal,
  Trash2,
} from "lucide-react";
import { useApp } from "../app/context";
import { api, type CardDocument } from "../lib/api";
import { Button, Choice, ErrorBox, Field, Range } from "../components/ui";

type Platform = "bilibili" | "douyin" | "github";
type Offset = { x: number; y: number };
type Style = CardDocument["style"] & { positions?: Record<string, Offset> };
type Scheme = { id: string; name: string; readonly: boolean; style: Style };
type Catalog = { active: string; schemes: Scheme[] };
type ElementBox = {
  id: string;
  label: string;
  x: number;
  y: number;
  width: number;
  height: number;
};
const drafts = new Map<Platform, { schemeId: string; style: Style }>();
const copy = <T,>(value: T): T => JSON.parse(JSON.stringify(value));

export default function Editor() {
  const { t, session, doc, message, preferences } = useApp();
  const [platform, setPlatform] = useState<Platform>(() =>
    ["bilibili", "douyin", "github"].includes(doc.platform || "")
      ? (doc.platform as Platform)
      : "bilibili",
  );
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [schemeId, setSchemeId] = useState("default");
  const [style, setStyle] = useState<Style | null>(null);
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [confirmation, setConfirmation] = useState<{
    title: string;
    label: string;
    action: () => void;
  } | null>(null);
  const [copyOpen, setCopyOpen] = useState(false);
  const [copyName, setCopyName] = useState("");
  const [error, setError] = useState("");
  const [svg, setSvg] = useState("");
  const [elements, setElements] = useState<ElementBox[]>([]);
  const [selected, setSelected] = useState("title");
  const [previewBusy, setPreviewBusy] = useState(false);
  const [tab, setTab] = useState("position");
  const [coverSection, setCoverSection] = useState("geometry");
  const [mobilePanel, setMobilePanel] = useState("canvas");
  const inspector = useRef<HTMLDivElement>(null);
  usePageMotion(inspector, tab === "position" ? 0 : 1, `${tab}/${coverSection}`);
  const [guides, setGuides] = useState<{x?:number; y?:number}>({});
  const canvas = useRef<HTMLDivElement>(null);
  const drag = useRef<{
    id: string;
    startX: number;
    startY: number;
    offset: Offset;
    inverse: DOMMatrix;
    moved: boolean;
    before: Style;
  } | null>(null);
  const scheme = catalog?.schemes.find((entry) => entry.id === schemeId);
  const readonly = !session?.authenticated || !scheme || scheme.readonly;
  const baseStyle = useMemo(
    () => (style ? JSON.stringify({ ...style, positions: {} }) : ""),
    [style],
  );

  useEffect(() => {
    const controller = new AbortController();
    setCatalog(null);
    setStyle(null);
    setSvg("");
    setError("");
    api(`/cards/layouts/${platform}`, undefined, "GET", controller.signal)
      .then((value: Catalog) => {
        if (controller.signal.aborted) return;
        setCatalog(value);
        const draft = drafts.get(platform);
        const initial =
          value.schemes.find(
            (entry) => entry.id === (draft?.schemeId || value.active),
          ) || value.schemes[0];
        const restore =
          draft && initial.id === draft.schemeId && !initial.readonly;
        setSchemeId(initial.id);
        setStyle(copy(restore ? draft.style : initial.style));
        setDirty(!!restore);
      })
      .catch((e) => {
        if (!controller.signal.aborted) setError(e.message);
      });
    return () => controller.abort();
  }, [platform]);

  useEffect(() => {
    if (!baseStyle) return;
    const controller = new AbortController();
    setPreviewBusy(true);
    const timer = setTimeout(() => {
      api(
        "/cards/layout-preview",
        { platform, style: JSON.parse(baseStyle) },
        "POST",
        controller.signal,
      )
        .then((value) => {
          if (controller.signal.aborted) return;
          setSvg(value.svg);
          setElements(value.elements);
          setError("");
        })
        .catch((e) => {
          if (!controller.signal.aborted) setError(e.message);
        })
        .finally(() => {
          if (!controller.signal.aborted) setPreviewBusy(false);
        });
    }, 180);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [baseStyle, platform]);

  useLayoutEffect(() => {
    canvas.current
      ?.querySelectorAll<SVGGElement>("[data-layout-element]")
      .forEach((node) => {
        const offset = style?.positions?.[node.dataset.layoutElement || ""];
        if (offset)
          node.setAttribute("transform", `translate(${offset.x} ${offset.y})`);
        else node.removeAttribute("transform");
      });
  }, [svg, style?.positions]);

  useEffect(() => {
    if (!style || !catalog || !scheme) return;
    if (dirty) drafts.set(platform, { schemeId, style: copy(style) });
    else drafts.delete(platform);
  }, [platform, schemeId, style, dirty, catalog, scheme]);
  function leaveDraft(action: () => void) {
    if (!dirty) {
      action();
      return;
    }
    setConfirmation({
      title: t("放弃尚未保存的布局修改？", "Discard unsaved layout changes?"),
      label: t("放弃修改", "Discard changes"),
      action: () => {
        drafts.delete(platform);
        action();
      },
    });
  }
  useEffect(() => {
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);
  function update(field: string, value: unknown) {
    if (readonly || busy) return;
    setStyle((previous) =>
      previous ? { ...previous, [field]: value } : previous,
    );
    setDirty(true);
  }
  function move(id: string, x: number, y: number, snap = false) {
    if (readonly || busy || !Number.isFinite(x) || !Number.isFinite(y)) return;
    const target = elements.find(entry => entry.id === id);
    if (!target) return;
    const lines: {x?:number; y?:number} = {};
    if (snap && preferences.editor_snap) {
      const screen = canvas.current?.querySelector('svg')?.getScreenCTM();
      const threshold = preferences.editor_snap_threshold / Math.max(.01, Math.hypot(screen?.a || 1, screen?.b || 0));
      const others = elements.filter(entry => entry.id !== id).map(entry => ({...entry, x:entry.x+(style?.positions?.[entry.id]?.x || 0), y:entry.y+(style?.positions?.[entry.id]?.y || 0)}));
      const nearest = (positions:number[], destinations:number[]) => {
        let best = threshold + .001, delta = 0, line: number|undefined;
        for (const destination of destinations) for (const position of positions) {
          const distance = Math.abs(destination-position);
          if (distance < best) {best=distance;delta=destination-position;line=destination;}
        }
        return {delta,line};
      };
      const horizontal = nearest([target.x+x,target.x+x+target.width/2,target.x+x+target.width], [0,600,1200,...others.flatMap(entry=>[entry.x,entry.x+entry.width/2,entry.x+entry.width])]);
      const vertical = nearest([target.y+y,target.y+y+target.height/2,target.y+y+target.height], [0,315,630,...others.flatMap(entry=>[entry.y,entry.y+entry.height/2,entry.y+entry.height])]);
      x+=horizontal.delta; y+=vertical.delta; lines.x=horizontal.line;lines.y=vertical.line;
    }
    if (preferences.editor_bounds) {
      const boundedX = Math.max(-target.x,Math.min(1200-target.x-target.width,x));
      const boundedY = Math.max(-target.y,Math.min(630-target.y-target.height,y));
      if (boundedX!==x) delete lines.x;
      if (boundedY!==y) delete lines.y;
      if (!snap && (boundedX!==x || boundedY!==y)) message(t('已限制在画布边界内','Position constrained to the canvas'),'warning');
      x=boundedX;y=boundedY;
    }
    setGuides(lines);
    setStyle(previous => previous ? {...previous,positions:{...previous.positions,[id]:{x:Math.max(-1200,Math.min(1200,Math.round(x))),y:Math.max(-630,Math.min(630,Math.round(y)))}}}:previous);
    setDirty(true);
  }
  function selectScheme(id: string) {
    if (id === schemeId) return;
    const next = catalog?.schemes.find((entry) => entry.id === id);
    if (!next) return;
    leaveDraft(() => {
      setSchemeId(id);
      setStyle(copy(next.style));
      setDirty(false);
      setError("");
    });
  }
  async function createCopy() {
    if (!style) return;
    const name = copyName;
    if (!name.trim()) return;
    const id = crypto.randomUUID();
    setBusy(true);
    try {
      const value = await api(
        `/cards/layouts/${platform}/${id}`,
        { name: name.trim(), style, constrain: preferences.editor_bounds },
        "PUT",
      );
      setCatalog(value);
      setSchemeId(id);
      setCopyOpen(false);
      setDirty(false);
      message(t("已创建方案，可开始调整位置", "Layout created; ready to edit"));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function apply() {
    if (!style || !scheme || !session?.authenticated) return;
    setBusy(true);
    setError("");
    try {
      if (!scheme.readonly && dirty) {
        const saved = await api(
          `/cards/layouts/${platform}/${schemeId}`,
          { name: scheme.name, style, constrain: preferences.editor_bounds },
          "PUT",
        );
        setCatalog(saved);
        setDirty(false);
      }
      const value = await api(
        `/cards/layouts/${platform}/active`,
        { id: schemeId },
        "PUT",
      );
      setCatalog(value);
      message(
        t(
          "已应用，此平台所有出图请求立即生效",
          "Applied to all card requests for this platform",
        ),
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function remove() {
    if (!scheme || scheme.readonly) return;
    setBusy(true);
    try {
      const value: Catalog = await api(
        `/cards/layouts/${platform}/${schemeId}`,
        {},
        "DELETE",
      );
      setCatalog(value);
      const next = value.schemes.find((entry) => entry.id === value.active)!;
      setSchemeId(next.id);
      setStyle(copy(next.style));
      setDirty(false);
      message(t("方案已删除", "Layout deleted"));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  function startDrag(event: PointerEvent<HTMLButtonElement>, box: ElementBox) {
    setSelected(box.id);
    if (readonly || busy || !style || event.button !== 0) return;
    const matrix = canvas.current?.querySelector('svg')?.getScreenCTM();
    if (!matrix) return;
    const inverse = matrix.inverse();
    const start = new DOMPoint(event.clientX,event.clientY).matrixTransform(inverse);
    event.currentTarget.setPointerCapture(event.pointerId);
    drag.current = {
      id: box.id,
      startX: start.x,
      startY: start.y,
      offset: style.positions?.[box.id] || { x: 0, y: 0 },
      inverse,
      moved: false,
      before: copy(style),
    };
  }
  const box = elements.find((entry) => entry.id === selected);
  const offset = style?.positions?.[selected] || { x: 0, y: 0 };
  const outside = elements.some(entry => {
    const position = style?.positions?.[entry.id] || {x:0,y:0};
    return entry.x+position.x<-.5 || entry.y+position.y<-.5 || entry.x+position.x+entry.width>1200.5 || entry.y+position.y+entry.height>630.5;
  });
  const activeName = catalog?.schemes.find(
    (entry) => entry.id === catalog.active,
  )?.name;
  return (
    <>
      <div className="page-title">
        <div>
          <span className="page-icon">
            <SlidersHorizontal size={21} />
          </span>
          <h1>{t("编辑台", "Layout editor")}</h1>
        </div>
        <span className="pill">
          {dirty
            ? t("未保存", "Unsaved")
            : activeName
              ? `${t("使用中", "Active")} · ${activeName}`
              : t("加载中", "Loading")}
        </span>
      </div>
      {confirmation && (
        <Modal.Backdrop
          isOpen
          isDismissable
          onOpenChange={(open) => {
            if (!open) setConfirmation(null);
          }}
        >
          <Modal.Container placement="center">
            <Modal.Dialog
              className="panel layout-copy-dialog"
              aria-label={confirmation.title}
            >
              <h2>{confirmation.title}</h2>
              <div className="row">
                <Button
                  variant="tertiary"
                  onPress={() => setConfirmation(null)}
                >
                  {t("取消", "Cancel")}
                </Button>
                <Button
                  onPress={() => {
                    confirmation.action();
                    setConfirmation(null);
                  }}
                >
                  {confirmation.label}
                </Button>
              </div>
            </Modal.Dialog>
          </Modal.Container>
        </Modal.Backdrop>
      )}
      {copyOpen && (
        <Modal.Backdrop
          isOpen
          isDismissable={!busy}
          onOpenChange={(open) => {
            if (!open && !busy) setCopyOpen(false);
          }}
        >
          <Modal.Container placement="center">
            <Modal.Dialog
              className="panel layout-copy-dialog"
              aria-label={t("复制布局方案", "Duplicate layout")}
            >
              <h2>{t("复制布局方案", "Duplicate layout")}</h2>
              <Field
                label={t("方案名称", "Layout name")}
                value={copyName}
                onChange={setCopyName}
                disabled={busy}
              />
              <div className="row">
                <Button
                  variant="tertiary"
                  onPress={() => setCopyOpen(false)}
                  isDisabled={busy}
                >
                  {t("取消", "Cancel")}
                </Button>
                <Button
                  onPress={createCopy}
                  isDisabled={
                    busy || !copyName.trim() || copyName.trim().length > 60
                  }
                >
                  {busy
                    ? t("创建中", "Creating")
                    : t("创建方案", "Create layout")}
                </Button>
              </div>
              <ErrorBox error={error} />
            </Modal.Dialog>
          </Modal.Container>
        </Modal.Backdrop>
      )}
      <ErrorBox error={copyOpen ? "" : error} />
      <div className="layout-toolbar panel" data-tour="editor-layout">
        <Choice
          label={t("平台", "Platform")}
          value={platform}
          disabled={busy}
          onChange={(value) => {
            if (value !== platform)
              leaveDraft(() => {
                setDirty(false);
                setPlatform(value as Platform);
              });
          }}
          options={[
            ["bilibili", "哔哩哔哩"],
            ["douyin", "抖音"],
            ["github", "GitHub"],
          ]}
        />
        <Choice
          label={t("布局方案", "Layout")}
          value={schemeId}
          onChange={selectScheme}
          disabled={!catalog || busy}
          options={(catalog?.schemes || []).map((entry) => [
            entry.id,
            `${entry.id === "default" ? t("默认方案", "Default layout") : entry.name}${entry.id === catalog?.active ? t(" · 使用中", " · Active") : ""}`,
          ])}
        />
        <div className="layout-actions" data-tour="editor-apply">
          <Button
            variant="secondary"
            onPress={() => {
              setCopyName(t("自定义方案", "Custom layout"));
              setCopyOpen(true);
            }}
            isDisabled={!style || busy || !session?.authenticated}
          >
            <Copy size={16} />
            {t("复制为新方案", "Duplicate")}
          </Button>
          <Button
            onPress={apply}
            isDisabled={
              !scheme ||
              busy ||
              !session?.authenticated ||
              (!dirty && catalog?.active === schemeId)
            }
          >
            <Save size={16} />
            {busy
              ? t("保存中", "Saving")
              : dirty
                ? t("保存并应用", "Save & apply")
                : t("应用方案", "Apply layout")}
          </Button>
        </div>
      </div>
      <div className="layout-mobile-tabs">
        <Button
          variant={mobilePanel === "canvas" ? "secondary" : "tertiary"}
          onPress={() => setMobilePanel("canvas")}
        >
          {t("画布", "Canvas")}
        </Button>
        <Button
          variant={mobilePanel === "settings" ? "secondary" : "tertiary"}
          onPress={() => setMobilePanel("settings")}
        >
          {t("位置与样式", "Position & style")}
        </Button>
      </div>
      <div className={`layout-studio show-${mobilePanel}`}>
        <section className="panel layout-canvas-panel">
          <div className="section-heading">
            <h2>
              <Move size={17} />
              {t("布局画布", "Layout canvas")}
            </h2>
            <span className="subtle">
              {previewBusy ? t("渲染中", "Rendering") : "1200 × 630"}
            </span>
          </div>
          <div className="layout-canvas-area">
            <div className="layout-canvas" data-platform={platform} data-tour="editor-canvas" ref={canvas} aria-busy={previewBusy}>
              <div
                className="layout-svg"
                dangerouslySetInnerHTML={{ __html: svg }}
              />
              {guides.x!==undefined && <div className="snap-guide snap-guide-x" style={{left:`${guides.x/12}%`}}/>}
              {guides.y!==undefined && <div className="snap-guide snap-guide-y" style={{top:`${guides.y/6.3}%`}}/>}
              {svg &&
                elements.map((entry) => {
                  const position = style?.positions?.[entry.id] || {
                    x: 0,
                    y: 0,
                  };
                  return (
                    <button
                      key={entry.id}
                      type="button"
                      className={`layout-handle ${selected === entry.id ? "is-selected" : ""}`}
                      data-element={entry.id}
                      aria-label={t("移动", "Move") + " " + entry.label}
                      aria-pressed={selected === entry.id}
                      style={{
                        left: `${(entry.x + position.x) / 12}%`,
                        top: `${(entry.y + position.y) / 6.3}%`,
                        width: `${entry.width / 12}%`,
                        height: `${entry.height / 6.3}%`,
                      }}
                      onFocus={() => setSelected(entry.id)}
                      onPointerDown={(event) => startDrag(event, entry)}
                      onPointerMove={(event) => {
                        const current = drag.current;
                        if (!current || current.id !== entry.id) return;
                        const point = new DOMPoint(event.clientX,event.clientY).matrixTransform(current.inverse);
                        const distance = Math.hypot(point.x-current.startX,point.y-current.startY);
                        const scale = Math.hypot(current.inverse.a,current.inverse.b);
                        if (!current.moved && distance<3*scale) return;
                        current.moved=true;
                        move(entry.id,current.offset.x+point.x-current.startX,current.offset.y+point.y-current.startY,!event.altKey);
                      }}
                      onPointerUp={() => {
                        drag.current = null;
                        setGuides({});
                      }}
                      onLostPointerCapture={() => {
                        drag.current = null;
                        setGuides({});
                      }}
                      onPointerCancel={() => {
                        if (drag.current) setStyle(drag.current.before);
                        drag.current = null;
                        setGuides({});
                      }}
                      onKeyDown={(event) => {
                        const steps: Record<string, Offset> = {
                          ArrowLeft: { x: -1, y: 0 },
                          ArrowRight: { x: 1, y: 0 },
                          ArrowUp: { x: 0, y: -1 },
                          ArrowDown: { x: 0, y: 1 },
                        };
                        if (!steps[event.key]) return;
                        event.preventDefault();
                        const step = event.shiftKey ? 10 : 1;
                        move(
                          entry.id,
                          position.x + steps[event.key].x * step,
                          position.y + steps[event.key].y * step,
                        );
                      }}
                    >
                      <span>{entry.label}</span>
                    </button>
                  );
                })}
            </div>
          </div>
          {outside && <p className="canvas-warning" role="status">{t('方案含越界元素：移动回画布，或在设置中关闭越界限制后保存。','Some elements are outside the canvas. Move them inside or disable boundary constraints before saving.')}</p>}
          <div className="layout-canvas-note">
            {readonly ? (
              <>
                <LockKeyhole size={14} />
                {!session?.authenticated
                  ? t(
                      "登录管理员后可保存和应用布局",
                      "Sign in as administrator to save and apply layouts",
                    )
                  : t(
                      "默认方案只读，复制后即可调整",
                      "Duplicate the read-only default to edit",
                    )}
              </>
            ) : (
              t(
                "拖动元素调整位置 · 方向键微调 · Shift 加速",
                "Drag to position · Arrow keys to nudge · Shift for larger steps",
              )
            )}
          </div>
        </section>
        <section className="panel layout-inspector">
          <div className="layout-inspector-tabs">
            <Button
              variant={tab === "position" ? "secondary" : "tertiary"}
              onPress={() => setTab("position")}
            >
              {t("位置", "Position")}
            </Button>
            <Button
              variant={tab === "image" ? "secondary" : "tertiary"}
              onPress={() => setTab("image")}
            >
              {t("封面样式", "Cover style")}
            </Button>
          </div>
          <div ref={inspector} className="layout-inspector-body">
            {tab === "position" ? (
              <div className="form-stack">
                <Choice
                  label={t("元素", "Element")}
                  value={selected}
                  onChange={setSelected}
                  options={elements.map((entry) => [entry.id, entry.label])}
                />
                <div className="form-grid">
                  <Field
                    label="X"
                    type="number"
                    value={box ? Math.round(box.x + offset.x) : 0}
                    disabled={readonly || busy}
                    onChange={(value) => {
                      if (box && value !== "")
                        move(selected, Number(value) - box.x, offset.y);
                    }}
                  />
                  <Field
                    label="Y"
                    type="number"
                    value={box ? Math.round(box.y + offset.y) : 0}
                    disabled={readonly || busy}
                    onChange={(value) => {
                      if (box && value !== "")
                        move(selected, offset.x, Number(value) - box.y);
                    }}
                  />
                </div>
                <Button
                  variant="secondary"
                  isDisabled={readonly || busy || (!offset.x && !offset.y)}
                  onPress={() => move(selected, 0, 0)}
                >
                  <RotateCcw size={15} />
                  {t("重置此元素位置", "Reset element position")}
                </Button>
                <p className="field-hint">
                  {t(
                    "内容由请求自动填充，方案只保存布局与样式。",
                    "Requests supply the content; layouts store positions and styles only.",
                  )}
                </p>
              </div>
            ) : (
              style && (
                <>
                  <div className="layout-cover-tabs">
                    {[
                      ["geometry", t("尺寸", "Size")],
                      ["image", t("图像", "Image")],
                      ["fade", t("渐隐", "Fade")],
                    ].map(([id, label]) => (
                      <Button
                        key={id}
                        size="sm"
                        variant={coverSection === id ? "secondary" : "tertiary"}
                        onPress={() => setCoverSection(id)}
                      >
                        {label}
                      </Button>
                    ))}
                  </div>
                  <fieldset
                    disabled={readonly || busy}
                    className="layout-style-fields form-stack"
                  >
                    {coverSection === "geometry" && (
                      <>
                        <div className="layout-size-grid">
                          <Field
                            label={t("封面宽度", "Cover width")}
                            type="number"
                            value={
                              style.cover_width || elements[0]?.width || 418
                            }
                            min={40}
                            max={900}
                            disabled={readonly || busy}
                            onChange={(v) => {
                              if (v)
                                update(
                                  "cover_width",
                                  Math.min(900, Math.max(40, Number(v))),
                                );
                            }}
                          />
                          <Field
                            label={t("封面高度", "Cover height")}
                            type="number"
                            value={
                              style.cover_height || elements[0]?.height || 286
                            }
                            min={40}
                            max={550}
                            disabled={readonly || busy}
                            onChange={(v) => {
                              if (v)
                                update(
                                  "cover_height",
                                  Math.min(550, Math.max(40, Number(v))),
                                );
                            }}
                          />
                        </div>
                        <Range
                          label={t("圆角", "Corner radius")}
                          value={style.cover_radius ?? 28}
                          min={0}
                          max={100}
                          step={1}
                          onChange={(v) => update("cover_radius", v)}
                        />
                      </>
                    )}
                    {coverSection === "image" && (
                      <>
                        <Range
                          label={t("模糊", "Blur")}
                          value={style.image_blur || 0}
                          min={0}
                          max={24}
                          step={1}
                          onChange={(v) => update("image_blur", v)}
                        />
                        <Range
                          label={t("透明度", "Opacity")}
                          value={style.image_opacity ?? 1}
                          min={0}
                          max={1}
                          step={0.05}
                          onChange={(v) => update("image_opacity", v)}
                        />
                      </>
                    )}
                    {coverSection === "fade" && (
                      <>
                        <Range
                          label={t("渐隐强度", "Fade strength")}
                          value={style.fade_strength ?? 1}
                          min={0}
                          max={1}
                          step={0.05}
                          onChange={(v) => update("fade_strength", v)}
                        />
                        <Range
                          label={t("渐隐起点", "Fade start")}
                          value={style.fade_start ?? 0.42}
                          min={0}
                          max={0.95}
                          step={0.05}
                          onChange={(v) => update("fade_start", v)}
                        />
                        <Choice
                          label={t("渐隐方向", "Fade direction")}
                          value={style.fade_direction || "right"}
                          disabled={readonly || busy}
                          onChange={(v) => update("fade_direction", v)}
                          options={[
                            ["right", t("向右", "Right")],
                            ["left", t("向左", "Left")],
                            ["top", t("向上", "Up")],
                            ["bottom", t("向下", "Down")],
                          ]}
                        />
                      </>
                    )}
                  </fieldset>
                </>
              )
            )}
          </div>
          <div className="layout-inspector-footer">
            <span className="field-hint">
              {t(
                "应用后此平台所有出图入口立即使用该方案。",
                "Applies immediately to every card entry point for this platform.",
              )}
            </span>
            {scheme && !scheme.readonly && (
              <Button
                variant="tertiary"
                isDisabled={
                  busy ||
                  catalog?.active === schemeId ||
                  !session?.authenticated
                }
                onPress={() =>
                  setConfirmation({
                    title: t("删除此方案？", "Delete this layout?"),
                    label: t("删除方案", "Delete layout"),
                    action: () => {
                      void remove();
                    },
                  })
                }
              >
                <Trash2 size={15} />
                {t("删除方案", "Delete layout")}
              </Button>
            )}
          </div>
        </section>
      </div>
    </>
  );
}
