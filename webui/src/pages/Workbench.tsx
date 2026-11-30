import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ArrowRight,
  FlaskConical,
  Link,
  LoaderCircle,
  Play,
  Square,
} from "lucide-react";
import { Tabs } from "@heroui/react";
import { api } from "../lib/api";
import { useApp } from "../app/context";
import {
  Button,
  Field,
  Choice,
  ErrorBox,
  CardPreview,
  Code,
  ExportButtons,
  CopyButton,
} from "../components/ui";
const samples = [
  ["Bilibili", "https://www.bilibili.com/video/BV15kVJzYE5N/"],
  ["抖音", "https://www.iesdouyin.com/share/video/7634486870264597775/"],
  ["GitHub", "https://github.com/ransen1337-star/Cortex"],
];
export default function Workbench() {
  const { t, setDoc, session } = useApp();
  const navigate = useNavigate();
  const [url, setUrl] = useState(
    () => sessionStorage.getItem("cortex.test-url") || "",
  );
  const [style, setStyle] = useState("cortex");
  const [preset, setPreset] = useState(session?.defaults?.preset || "balanced");
  const [mode, setMode] = useState(session?.defaults?.mode || "png");
  const [result, setResult] = useState<any>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [time, setTime] = useState(0);
  const abort = useRef<AbortController | null>(null);
  const seq = useRef(0);
  useEffect(
    () => () => {
      abort.current?.abort();
      seq.current++;
    },
    [],
  );
  function updateUrl(value: string) {
    abort.current?.abort();
    seq.current++;
    setBusy(false);
    setResult(null);
    setError("");
    setUrl(value);
  }
  function updateStyle(value: string) {
    abort.current?.abort();
    seq.current++;
    setBusy(false);
    setResult(null);
    setStyle(value);
  }
  async function run() {
    abort.current?.abort();
    const current = ++seq.current;
    const controller = new AbortController();
    abort.current = controller;
    setBusy(true);
    setError("");
    setResult(null);
    sessionStorage.setItem("cortex.test-url", url);
    const start = performance.now();
    try {
      const data = await api(
        "/inspect",
        { url, style },
        "POST",
        controller.signal,
      );
      if (current === seq.current) {
        setResult(data);
        setTime(Math.round(performance.now() - start));
      }
    } catch (e) {
      if (!controller.signal.aborted && current === seq.current)
        setError((e as Error).message);
    } finally {
      if (current === seq.current) setBusy(false);
    }
  }
  return (
    <>
      <div className="page-title">
        <div>
          <span className="page-icon">
            <FlaskConical size={21} />
          </span>
          <h1>{t("测试台", "Workbench")}</h1>
        </div>
        <span className="subtle">Bilibili / Douyin / GitHub</span>
      </div>
      <section className="panel input-panel" data-tour="workbench-input">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            run();
          }}
        >
          <div className="link-row">
            <Link size={19} />
            <Field
              label={t("公开链接", "Public link")}
              value={url}
              onChange={updateUrl}
              placeholder="https://…"
            />
            <Button type="submit" isDisabled={!url.trim() || busy}>
              {busy ? (
                <LoaderCircle size={16} className="spin" />
              ) : (
                <Play size={16} />
              )}{" "}
              {t("解析", "Analyze")}
            </Button>
            {busy && (
              <Button
                variant="tertiary"
                aria-label={t("取消", "Cancel")}
                onPress={() => {
                  seq.current++;
                  abort.current?.abort();
                  setBusy(false);
                }}
              >
                <Square size={16} />
              </Button>
            )}
          </div>
        </form>
        <div className="input-bottom">
          <div className="examples">
            <span>{t("试一试", "Try")}</span>
            {samples.map(([name, link]) => (
              <button key={name} onClick={() => updateUrl(link)}>
                {name === "抖音" ? t("抖音", "Douyin") : name}
                <ArrowRight size={12} />
              </button>
            ))}
          </div>
          <div className="compact-choices">
            <Choice
              label={t("预览格式", "Preview format")}
              value={mode}
              onChange={setMode}
              options={[
                ["svg", "SVG"],
                ["png", "PNG"],
              ]}
            />
            <Choice
              label={t("PNG 预设", "PNG preset")}
              value={preset}
              onChange={setPreset}
              options={[
                ["performance", t("快速", "Fast")],
                ["balanced", t("均衡", "Balanced")],
                ["quality", t("高质量", "Quality")],
              ]}
            />
            <Choice
              label={t("GitHub 风格", "GitHub style")}
              value={style}
              onChange={updateStyle}
              options={[
                ["cortex", "Cortex"],
                ["official", t("官方", "Official")],
              ]}
            />
          </div>
        </div>
        <ErrorBox error={error} />
      </section>
      <div className="section-heading" data-tour="workbench-result">
        <h2>{t("解析结果", "Result")}</h2>
        <div className="row">
          {result && (
            <span className="pill">
              <span className="dot" />
              {result.platform} · {time.toLocaleString()} ms
            </span>
          )}
          {result?.document && (
            <Button
              variant="tertiary"
              size="sm"
              onPress={() => {
                setDoc(result.document);
                navigate("/editor");
              }}
            >
              {t("去编辑", "Open editor")}
              <ArrowRight size={15} />
            </Button>
          )}
        </div>
      </div>
      <Tabs
        aria-label={t("结果视图", "Result view")}
        defaultSelectedKey="preview"
      >
        <Tabs.List>
          <Tabs.Tab id="preview">
            {t("卡片", "Card")}
            <Tabs.Indicator />
          </Tabs.Tab>
          <Tabs.Tab id="json">
            JSON
            <Tabs.Indicator />
          </Tabs.Tab>
        </Tabs.List>
        <Tabs.Panel id="preview">
          <CardPreview
            document={result?.document}
            mode={mode}
            preset={preset}
            external={result?.card_url}
          />
          <div className="preview-footer">
            <span className="subtle">1200 × 630</span>
            <div className="row">
              {result && (
                <CopyButton
                  value={JSON.stringify(result.result, null, 2)}
                  label={t("复制 JSON", "Copy JSON")}
                />
              )}
              <ExportButtons
                document={result?.document || null}
                external={result?.card_url}
                preset={preset}
              />
            </div>
          </div>
        </Tabs.Panel>
        <Tabs.Panel id="json">
          {result ? (
            <Code value={result.result} />
          ) : (
            <div className="json-empty">
              {t("解析后查看返回数据", "Analyze a link to view its response")}
            </div>
          )}
        </Tabs.Panel>
      </Tabs>
    </>
  );
}
