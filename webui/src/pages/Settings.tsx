import { SelectionIndicator } from "../components/SelectionIndicator";
import { usePageMotion } from "../app/motion";
import { Modal } from "@heroui/react";
import { beginRestart, RESTART_MOTION } from "../app/loading";
import { useEffect, useRef, useState, type CSSProperties } from "react";
import { useBlocker } from "react-router-dom";
import Markdown from "react-markdown";
import {
  BookOpen,
  Download,
  History,
  LoaderCircle,
  RefreshCw,
  Settings2,
} from "lucide-react";
import { useApp } from "../app/context";
import { api } from "../lib/api";
import { Button, Field, Choice, Toggle, ErrorBox, ConfirmDialog } from "../components/ui";
const groups = [
  ["service", "服务与访问", "Service & access"],
  ["access", "API 与权限", "API & permissions"],
  ["connection", "平台连接", "Platform connections"],
  ["cache", "缓存", "Cache"],
  ["render", "渲染与输出", "Rendering & output"],
  ["performance", "性能", "Performance"],
  ["editor", "编辑辅助", "Editor"],
  ["updates", "更新", "Updates"],
  ["help", "帮助", "Help"],
];
const categoryGroups: Record<string, string[]> = {
  render: ["render", "output"],
  service: ["service", "network"],
  access: ["access", "api"],
  connection: ["connection"],
  cache: ["cache"],
};
const labels: Record<string, [string, string]> = {
  host: ["监听地址", "Listen address"],
  port: ["端口", "Port"],
  webui_enabled: ["启用网页扩展", "Enable WebUI"],
  public_url: ["公开地址", "Public URL"],
  access_mode: ["访问模式", "Access mode"],
  trusted_proxies: ["可信代理 IP / CIDR", "Trusted proxies IP / CIDR"],
  http_proxy: ["HTTP 代理", "HTTP proxy"],
  https_proxy: ["HTTPS 代理", "HTTPS proxy"],
  no_proxy: ["代理例外", "Proxy exceptions"],
  request_timeout: ["请求超时（秒）", "Request timeout (s)"],
  github_token: ["GitHub Token", "GitHub token"],
  parser_cache_ttl: ["解析缓存时间（秒）", "Parser cache TTL (s)"],
  parser_cache_capacity: ["解析缓存条数", "Parser cache entries"],
  inspect_cache_ttl: ["预览缓存时间（秒）", "Preview cache TTL (s)"],
  inspect_cache_capacity: ["预览缓存条数", "Preview cache entries"],
  image_cache_ttl: ["图片缓存时间（秒）", "Image cache TTL (s)"],
  image_cache_capacity: ["图片缓存条数", "Image cache entries"],
  renderer: ["渲染后端", "Renderer"],
  device: ["执行设备", "Execution device"],
  performance_profile: ["资源方案", "Resource profile"],
  max_concurrency: ["PNG 并发", "PNG concurrency"],
  render_timeout: ["渲染超时（秒）", "Render timeout (s)"],
  render_queue_timeout: ["排队超时（秒）", "Queue timeout (s)"],
  browser_sandbox: ["Chromium 沙箱", "Chromium sandbox"],
  browser_path: ["Chromium 路径", "Chromium path"],
  resvg_path: ["resvg 路径", "resvg path"],
  font_family: ["卡片字体", "Card font"],
  default_mode: ["默认格式", "Default format"],
  default_preset: ["图片质量", "Image quality"],
  guest_test: ["访客测试台", "Guest workbench"],
  guest_editor: ["访客编辑台", "Guest editor"],
  guest_docs: ["访客文档", "Guest documentation"],
  api_enabled: ["启用密钥 API", "Enable keyed API"],
  api_max_concurrency: ["API 总并发", "API concurrency"],
  theme: ["默认主题", "Default theme"],
  language: ["默认语言", "Default language"],
  motion: ["默认启用动效", "Motion by default"],
  editor_snap: ["默认自动吸附", "Snap by default"],
  editor_bounds: ["默认限制越界", "Keep within canvas by default"],
  editor_snap_threshold: ["默认吸附距离（px）", "Default snap threshold (px)"],
  update_cache_ttl: ["更新检查缓存时间（秒）", "Update check cache TTL (s)"],
  updates_enabled: ["允许内置更新", "Enable built-in updates"],
  version_source_url: ["版本信息地址", "Version source URL"],
  dependency_source: ["依赖安装来源", "Dependency source"],
  pip_index_url: ["pip 软件源", "pip package index"],
};
const optionNames: Record<string, [string, string]> = {
  auto: ["自动", "Auto"],
  cpu: ["CPU", "CPU"],
  gpu: ["GPU", "GPU"],
  eco: ["节能", "Energy saving"],
  balanced: ["均衡", "Balanced"],
  throughput: ["高吞吐", "Throughput"],
  custom: ["自定义", "Custom"],
  performance: ["快速", "Fast"],
  quality: ["高质量", "Quality"],
  local: ["本机", "Local"],
  lan: ["局域网", "LAN"],
  public: ["公网", "Public"],
  system: ["跟随系统", "System"],
  light: ["浅色", "Light"],
  dark: ["深色", "Dark"],
  zh: ["简体中文", "简体中文"],
  en: ["English", "English"],
  github: ["GitHub 依赖包", "GitHub dependency mirror"],
  pip: ["pip 软件源", "pip index"],
};
export default function Settings() {
  const {
    t,
    preferences,
    setPreferences,
    refreshSession,
    message,
  } = useApp();
  const categoryMenu = useRef<HTMLElement>(null);
  const categorySurface = useRef<HTMLElement>(null);
  const [section, setSection] = useState("render");
  usePageMotion(
    categorySurface,
    groups.findIndex(([key]) => key === section),
    section,
  );
  const [runtime, setRuntime] = useState<any>(null);
  const [settings, setSettings] = useState<Record<string, any>>({});
  const [changes, setChanges] = useState<Record<string, any>>({});
  const [fonts, setFonts] = useState<any[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [restart, setRestart] = useState(false);
  const [restartPrompt, setRestartPrompt] = useState(false);
  const [saving, setSaving] = useState(false);
  const restartPrompted = useRef(false);
  const inFlight = useRef(false);
  const latestChanges = useRef(changes);
  latestChanges.current = changes;
  const [nextUrl, setNextUrl] = useState("");
  const [password, setPassword] = useState("");
  const [budget, setBudget] = useState<any>(null);
  const dirty = Object.keys(changes).length > 0;
  useEffect(() => {
    if (!dirty) return;
    const before = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "";
    };
    addEventListener("beforeunload", before);
    return () => removeEventListener("beforeunload", before);
  }, [dirty]);
  const blocker = useBlocker(dirty || saving);
  async function load() {
    const data = await api("/state");
    setRuntime(data);
    setSettings(data.settings);
    setRestart(!!data.restart_fields?.length);
    setChanges({});
  }
  useEffect(() => {
    load().catch((e) => setError(e.message));
    api("/fonts")
      .then((v) => setFonts(v.fonts))
      .catch((e) => setError(e.message));
  }, []);
  function change(key: string, value: any) {
    setError("");
    setChanges((previous) => {
      const next = { ...previous, [key]: value };
      if ((!inFlight.current && value === settings[key]) ||
          (schema[key]?.secret && value === "") ||
          (key.startsWith("clear_") && !value))
        delete next[key];
      return next;
    });
  }
  async function save() {
    if (inFlight.current || !Object.keys(latestChanges.current).length) return;
    const submitted = { ...latestChanges.current };
    for (const [key, value] of Object.entries(submitted)) {
      const item = runtime?.schema[key];
      if (item?.type === "integer" &&
          (value === "" || !Number.isInteger(value) || value < item.minimum || value > item.maximum)) {
        setError(t(`${t(...labels[key])}：请输入 ${item.minimum}–${item.maximum} 之间的整数`,
          `${t(...labels[key])}: enter an integer from ${item.minimum} to ${item.maximum}`));
        return;
      }
    }
    inFlight.current = true;
    setSaving(true);
    setError("");
    try {
      const value = await api("/settings", submitted, "PUT");
      setSettings(value.settings);
      setChanges((previous) =>
        Object.fromEntries(
          Object.entries(previous).filter(
            ([key, current]) =>
              !(key in submitted) || submitted[key] !== current,
          ),
        ),
      );
      setRestart(value.restart_required);
      if (!value.restart_required) setRestartPrompt(false);
      setNextUrl(value.next_url);
      if (value.restart_required && !restartPrompted.current) {
        restartPrompted.current = true;
        setRestartPrompt(true);
      }
      await refreshSession();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      inFlight.current = false;
      setSaving(false);
    }
  }
  useEffect(() => {
    if (!runtime || !dirty || saving || error) return;
    const timer = setTimeout(() => {
      void save();
    }, 700);
    return () => clearTimeout(timer);
  }, [changes, runtime, saving, error]);
  useEffect(() => {
    if (blocker.state === "blocked" && !dirty && !saving) blocker.proceed();
  }, [blocker, dirty, saving]);
  async function restartNow() {
    setRestartPrompt(false);
    setBusy(true);
    const finish = beginRestart();
    try {
      const previous = await fetch("/health", {
        cache: "no-store",
        signal: AbortSignal.timeout(4000),
      }).then((r) => r.json());
      await api("/restart", {});
      let ready = false;
      for (let attempt = 0; attempt < 25; attempt++) {
        await new Promise((resolve) => setTimeout(resolve, 1500));
        try {
          const health = await fetch("/health", {
            cache: "no-store",
            signal: AbortSignal.timeout(4000),
          }).then((r) => r.json());
          if (
            health.status === "ok" &&
            health.launch_id !== previous.launch_id
          ) {
            ready = true;
            break;
          }
        } catch {
          /* Wait for the new process. */
        }
      }
      if (!ready)
        throw new Error(
          t(
            "请检查服务或使用新的地址连接",
            "Check the service or connect using its new address",
          ),
        );
      await load();
      await refreshSession();
      setRestart(false);
      restartPrompted.current = false;
    } catch (e) {
      setError((e as Error).message);
    } finally {
      finish();
      setBusy(false);
    }
  }
  const schema = runtime?.schema || {};
  const keys = Object.keys(schema).filter(
    (key) =>
      (categoryGroups[section] || [section]).includes(schema[key].group) &&
      !["gpu", "anonymous_api", "deployment_mode", "theme", "language", "motion", "version_source_url", "update_cache_ttl"].includes(key),
  );
  const available = keys.filter((key) => key !== "pip_index_url" ||
    (changes.dependency_source ?? settings?.dependency_source) === "pip");
  const title = groups.find(([id]) => id === section)!;
  const renderField = (key: string) => {
                    const item = schema[key];
                    const value = changes[key] ?? settings[key];
                    const overridden =
                      settings.environment_overrides?.includes(key);
                    const disabled =
                      overridden ||
                      busy ||
                      (key === "max_concurrency" &&
                        (changes.performance_profile ??
                          settings.performance_profile) !== "custom");
                    const label = t(...labels[key]);
                    return (
                      <div key={key} className="setting-field">
                        {item.type === "boolean" ? (
                          <Toggle
                            label={label}
                            value={!!value}
                            disabled={disabled}
                            onChange={(v) => change(key, v)}
                          />
                        ) : item.enum ? (
                          <Choice
                            label={label}
                            value={String(value)}
                            disabled={disabled}
                            onChange={(v) => change(key, v)}
                            options={item.enum.map((v: string) => [
                              v,
                              optionNames[v] ? t(...optionNames[v]) : v,
                              (key === "device" &&
                                v === "gpu" &&
                                ["resvg", "cairosvg"].includes(
                                  changes.renderer ?? settings.renderer,
                                )) ||
                                (key === "renderer" &&
                                  v !== "auto" &&
                                  !runtime.capabilities?.renderers?.[v]),
                            ])}
                          />
                        ) : key === "font_family" ? (
                          <Choice
                            searchable
                            label={label}
                            value={value || "default"}
                            disabled={disabled}
                            onChange={(v) =>
                              change(key, v === "default" ? "" : v)
                            }
                            options={[
                              ["default", t("默认", "Default")],
                              ...fonts.map(
                                (f) => [f.name, f.name] as [string, string],
                              ),
                              ...(value && !fonts.some((f) => f.name === value)
                                ? [[value, value] as [string, string]]
                                : []),
                            ]}
                          />
                        ) : (
                          <Field
                            label={label}
                            value={
                              item.secret ? changes[key] || "" : (value ?? "")
                            }
                            type={
                              item.secret
                                ? "password"
                                : item.type === "integer"
                                  ? "number"
                                  : "text"
                            }
                            disabled={disabled}
                            min={item.minimum}
                            max={item.maximum}
                            placeholder={
                              item.secret && settings[key + "_configured"]
                                ? t(
                                    "已配置，输入可替换",
                                    "Configured; enter to replace",
                                  )
                                : ""
                            }
                            onChange={(v) =>
                              change(
                                key,
                                item.type === "integer" && v !== "" ? Number(v) : v,
                              )
                            }
                          />
                        )}
                        {overridden && (
                          <p className="field-hint">
                            {t("由环境变量控制", "Controlled by environment")}:{" "}
                            {item.env}
                          </p>
                        )}
                        {key === "max_concurrency" && disabled && !overridden && (
                          <p className="field-hint">
                            {t("选择“自定义”资源方案后可修改并发数。", "Choose the Custom resource profile to change concurrency.")}
                          </p>
                        )}
                        {key === "device" &&
                          ["resvg", "cairosvg"].includes(changes.renderer ?? settings.renderer) && (
                          <p className="field-hint">
                            {t("当前渲染后端不支持 GPU。要使用 GPU，请先选择自动或 Chromium。", "The current renderer does not support GPU. Choose Auto or Chromium to use GPU.")}
                          </p>
                        )}
                        {item.secret && settings[key + "_configured"] && (
                          <Toggle
                            label={t("清除已保存值", "Clear saved value")}
                            disabled={disabled}
                            value={!!changes["clear_" + key]}
                            onChange={(v) => change("clear_" + key, v)}
                          />
                        )}
                      </div>
                    );

  };
  return (
    <>
      <div className="page-title" data-tour="settings">
        <div>
          <span className="page-icon">
            <Settings2 size={21} />
          </span>
          <h1>{t("设置", "Settings")}</h1>
        </div>
      </div>
      <div className="settings-layout">
        <nav
          ref={categoryMenu}
          className="settings-navigation"
          aria-label={t("设置分类", "Settings categories")}
        >
          <SelectionIndicator container={categoryMenu} active={section} />
          {groups.map(([id, zh, en]) => (
            <Button
              key={id}
              id={`settings-tab-${id}`}
              aria-controls="settings-panel"
              variant="tertiary"
              aria-pressed={id === section}
              onPress={() => {
                setSection(id);
              }}
            >
              {t(zh, en)}
            </Button>
          ))}
        </nav>
        <div className="settings-content">
          <section
            ref={categorySurface}
            id="settings-panel"
            role="region"
            aria-labelledby={`settings-tab-${section}`}
            className="panel settings-current"
          >
            <div className="section-heading">
              <h2>{t(title[1], title[2])}</h2>

            </div>
            {!runtime ? (
              <div role={error ? "alert" : "status"} className="settings-load-state">
                <p>{error || t("正在加载设置…", "Loading settings…")}</p>
                {error && <Button variant="secondary" onPress={() => {
                  setError("");
                  load().catch((e) => setError(e.message));
                }}>{t("重试加载", "Retry loading")}</Button>}
              </div>
            ) : (
              <>
                {section === "help" && <div className="personal-settings">
                  <div className="help-card">
                    <span className="help-card-icon"><BookOpen size={20}/></span>
                    <div><h3>{t("产品介绍与操作引导", "Product tour")}</h3><p>{t("按步骤了解主要功能。", "A short walkthrough of the main features.")}</p></div>
                    <Button variant="secondary" onPress={() => dispatchEvent(new Event("cortex:onboarding"))}>{t("重新观看", "Replay")}</Button>
                  </div>
                </div>}
                {section === "editor" && (
                  <div className="form-grid personal-settings">
                    <Toggle
                      label={t("自动吸附", "Snap to guides")}
                      value={preferences.editor_snap}
                      onChange={(v) => setPreferences({ editor_snap: v })}
                    />
                    <Toggle
                      label={t("限制元素越界", "Keep elements within canvas")}
                      value={preferences.editor_bounds}
                      onChange={(v) => setPreferences({ editor_bounds: v })}
                    />
                    <Field
                      label={t("吸附距离（px）", "Snap distance (px)")}
                      type="number"
                      min={1}
                      max={24}
                      value={preferences.editor_snap_threshold}
                      onChange={(v) =>
                        setPreferences({
                          editor_snap_threshold: Math.max(
                            1,
                            Math.min(24, Number(v) || 6),
                          ),
                        })
                      }
                    />
                  </div>
                )}
                <div className="form-grid">{available.map(renderField)}</div>
                {section === "service" && <div className={`access-mode-note mode-${changes.access_mode ?? settings.access_mode}`} role="status">
                  <strong>{t("当前访问范围", "Current access scope")}</strong>
                  {(changes.access_mode ?? settings.access_mode) === "local" && <p>{t("仅允许本机访问。监听地址留空时使用回环地址，不适合局域网共享。", "Only this computer can connect. A blank listen address uses loopback; this mode is not for LAN sharing.")}</p>}
                  {(changes.access_mode ?? settings.access_mode) === "lan" && <p>{t("同一私有网络中的设备可以访问。监听地址需使用 0.0.0.0 或局域网网卡地址，并建议设置管理员密码。", "Devices on private networks can connect. Bind to 0.0.0.0 or a LAN interface and set an administrator password.")}</p>}
                  {(changes.access_mode ?? settings.access_mode) === "public" && <p>{t("公网模式要求 HTTPS 公开地址、可信反向代理和管理员密码。先在代理层启用 TLS，再填写代理 IP/CIDR。", "Public mode requires an HTTPS URL, trusted reverse proxy, and administrator password. Enable TLS at the proxy before entering its IP/CIDR.")}</p>}
                </div>}
                {section === "connection" && <div className="platform-budget-row"><Button variant="tertiary" onPress={async () => { try { setBudget(await api("/github-budget")); } catch (e) { setError((e as Error).message); } }}>{t("查看 GitHub 配额", "GitHub budget")}</Button>{budget && <span>{budget.remaining} / {budget.limit}</span>}</div>}
                {section === "performance" && runtime.capabilities && (
                  <div className="runtime-summary">
                    <p>
                      {runtime.capabilities.platform} ·{" "}
                      {runtime.capabilities.architecture} ·{" "}
                      {runtime.capabilities.cpu_cores} CPU ·{" "}
                      {runtime.capabilities.available_memory_mb} MiB
                    </p>
                    <p>
                      {t("建议并发", "Suggested concurrency")}:{" "}
                      {runtime.capabilities.recommended_concurrency} · GPU:{" "}
                      {runtime.capabilities.gpu.available
                        ? t("可用", "Available")
                        : t("不可用", "Unavailable")}
                    </p>
                    {runtime.capabilities.gpu.reason && (
                      <p>{runtime.capabilities.gpu.reason}</p>
                    )}
                    <p>
                      {t("最近出图", "Last render")}:{" "}
                      {runtime.renderer.last_execution?.renderer || "—"} /{" "}
                      {runtime.renderer.last_execution?.device || "—"}
                    </p>
                    {runtime.renderer.last_execution?.fallback_reason && (
                      <p>{runtime.renderer.last_execution.fallback_reason}</p>
                    )}
                  </div>
                )}
                {section === "access" && (
                  <div className="settings-password-section">
                    <h3>{t("修改管理员密码", "Change admin password")}</h3>
                    <div className="password-settings">
                    <Field
                      label={t(
                        "管理员新密码（至少 12 位）",
                        "New admin password (12+ characters)",
                      )}
                      value={password}
                      type="password"
                      onChange={setPassword}
                    />
                    <Button
                      variant="secondary"
                      isDisabled={password.length < 12 || busy}
                      onPress={async () => {
                        setBusy(true);
                        try {
                          await api("/password", { password }, "PUT");
                          setPassword("");
                          await refreshSession();
                          message(t("密码已更新", "Password updated"));
                        } catch (e) {
                          setError((e as Error).message);
                        } finally {
                          setBusy(false);
                        }
                      }}
                    >
                      {t("更新密码", "Update password")}
                    </Button>
                    </div>
                  </div>
                )}
              </>
            )}
          </section>
          {section === "updates" && runtime && (
            <Updates
              managed={
                settings.deployment_mode === "container" ||
                !settings.updates_enabled
              }
            />
          )}
          <div className="save-bar">
            <div className={`autosave-state ${saving ? "is-saving" : dirty ? "is-pending" : "is-saved"}`} aria-live="polite">
              <i />
              {saving
                ? t("正在自动保存", "Autosaving")
                : dirty ? t("等待自动保存", "Autosave pending") : t("自动保存", "Autosaved")}
            </div>
            <div className="row">
              {error && dirty && (
                <Button variant="tertiary" isDisabled={saving} onPress={save}>
                  {t("重试", "Retry")}
                </Button>
              )}
              <Button
                variant="secondary"
                isDisabled={busy || dirty || saving}
                onPress={() => setRestartPrompt(true)}
              >
                <RefreshCw size={16} />
                {restart
                  ? t("重启服务 · 待生效", "Restart · pending changes")
                  : t("重启服务", "Restart service")}
              </Button>
            </div>
          </div>
          {restart && nextUrl && (
            <p>
              {t("重启后的地址", "Address after restart")}:{" "}
              <a href={nextUrl}>{nextUrl}</a>
            </p>
          )}
          <ErrorBox error={error} />
        </div>
      </div>
      {restartPrompt && (
        <Modal.Backdrop
          isOpen
          isDismissable
          onOpenChange={(open) => {
            if (!open) setRestartPrompt(false);
          }}
        >
          <Modal.Container>
            <Modal.Dialog
              className="panel settings-guard"
              aria-label={t("重启服务", "Restart service")}
            >
              <h2>{t("重启服务", "Restart service")}</h2>
              <p>
                {restart
                  ? t(
                      "修改已自动保存，重启后生效。",
                      "Changes were saved automatically. Restart to apply them.",
                    )
                  : t(
                      "重启期间连接会短暂中断。",
                      "The connection will briefly close during restart.",
                    )}
              </p>
              {restart && nextUrl && <div className="restart-address-note"><strong>{t("重启后访问地址", "Address after restart")}</strong><a href={nextUrl}>{nextUrl}</a></div>}
              <div className="row">
                <Button
                  variant="tertiary"
                  onPress={() => setRestartPrompt(false)}
                >
                  {t("稍后重启", "Restart later")}
                </Button>
                <Button
                  isDisabled={saving || dirty || busy}
                  onPress={restartNow}
                >
                  {t("重启", "Restart")}
                </Button>
              </div>
            </Modal.Dialog>
          </Modal.Container>
        </Modal.Backdrop>
      )}
      {blocker.state === "blocked" && !error && (
        <Modal.Backdrop isOpen isDismissable={false}>
          <Modal.Container>
            <Modal.Dialog
              className="panel settings-guard"
              aria-label={t("自动保存", "Autosave")}
            >
              <h2>{t("自动保存", "Autosave")}</h2>
              <p>
                {error ||
                  t(
                    "正在保存设置，完成后继续。",
                    "Saving settings before continuing.",
                  )}
              </p>
              <div className="row">
                <Button variant="secondary" onPress={() => blocker.reset()}>
                  {t("继续编辑", "Keep editing")}
                </Button>
                {error && <Button onPress={save}>{t("重试", "Retry")}</Button>}
              </div>
            </Modal.Dialog>
          </Modal.Container>
        </Modal.Backdrop>
      )}
    </>
  );
}
function Updates({ managed }: { managed: boolean }) {
  const { t, lang } = useApp();
  const [release, setRelease] = useState<any>(null);
  const [state, setState] = useState<any>({ stage: "idle" });
  const [points, setPoints] = useState<any[]>([]);
  const [version, setVersion] = useState("");
  const [changelog, setChangelog] = useState("");
  const [error, setError] = useState("");
  const [restorePage, setRestorePage] = useState(0);
  const [checking, setChecking] = useState(false);
  const [started, setStarted] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const previousLaunch = useRef("");
  const finishAnimation = useRef<(() => void) | null>(null);
  useEffect(
    () => () => {
      finishAnimation.current?.();
    },
    [],
  );
  async function check() {
    setChecking(true);
    setError("");
    try {
      const data = await api("/updates/release");
      setRelease(data);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setChecking(false);
    }
  }
  useEffect(() => {
    check();
    api("/state")
      .then((data) => {
        setPoints(data.restore_points);
        setVersion(data.project.version);
        setState(data.update);
      })
      .catch((e) => setError(e.message));
    api("/updates/changelog")
      .then((data) => setChangelog(data.content))
      .catch(() => {});
    fetch("/health", {cache: "no-store", signal: AbortSignal.timeout(3000)})
      .then(response => response.json())
      .then(value => { if (!previousLaunch.current) previousLaunch.current = value.launch_id || ""; })
      .catch(() => {});
  }, []);
  const active =
    started ||
    [
      "queued",
      "backup",
      "download",
      "dependencies",
      "verify",
      "restart",
      "restore",
    ].includes(state.stage);
  useEffect(() => {
    if (!active) return;
    let timer: ReturnType<typeof setTimeout>;
    let stopped = false;
    let failures = 0;
    async function reconnect() {
      if (!previousLaunch.current) return false;
      const health = await fetch("/health", {cache: "no-store", signal: AbortSignal.timeout(3000)})
        .then(response => response.ok ? response.json() : null).catch(() => null);
      if (stopped) return true;
      if (!health?.launch_id || health.launch_id === previousLaunch.current) return false;
      if (!finishAnimation.current) finishAnimation.current = beginRestart();
      timer = setTimeout(() => {
        finishAnimation.current?.();
        finishAnimation.current = null;
        timer = setTimeout(() => window.location.reload(), RESTART_MOTION.baseMs + 50);
      }, RESTART_MOTION.minimumMs);
      return true;
    }
    async function poll() {
      try {
        const data = await api("/updates/status");
        if (stopped) return;
        if (data.stage === "success" && await reconnect()) return;
        if (stopped) return;
        setState(data);
        if (data.stage === "restart" && !finishAnimation.current)
          finishAnimation.current = beginRestart();
        failures = 0;
        if (["failed", "success", "idle"].includes(data.stage)) {
          finishAnimation.current?.();
          finishAnimation.current = null;
          setStarted(false);
          api("/state")
            .then((v) => {
              if (!stopped) {
                setPoints(v.restore_points);
                setVersion(v.project.version);
              }
            })
            .catch(() => {});
          return;
        }
      } catch {
        if (stopped) return;
        if (await reconnect()) return;
        failures++;
        if (failures > 40) {
          finishAnimation.current?.();
          finishAnimation.current = null;
          setError(
            t(
              "连接未恢复，请检查服务或重新登录",
              "Connection did not recover; check the service or sign in again",
            ),
          );
          setStarted(false);
          return;
        }
      }
      timer = setTimeout(poll, 1500);
    }
    timer = setTimeout(poll, 1500);
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [active, t("连接", "connection")]);
  const [confirmation, setConfirmation] = useState<{path: string; text: string} | null>(null);
  const operation = (path: string, text: string) => setConfirmation({path, text});
  async function executeOperation(path: string) {
    setError("");
    setSubmitting(true);
    try {
      previousLaunch.current = await fetch("/health", {cache:"no-store", signal:AbortSignal.timeout(3000)}).then(r => r.json()).then(v => v.launch_id).catch(() => "");
      setState(await api(path, {}));
      setStarted(true);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSubmitting(false);
    }
  }
  const stageNames: Record<string, string> = {
    idle: t("就绪", "Ready"),
    queued: t("排队中", "Queued"),
    backup: t("创建还原点", "Creating restore point"),
    download: t("下载版本", "Downloading release"),
    dependencies: t("处理依赖", "Preparing dependencies"),
    verify: t("验证版本", "Verifying release"),
    restart: t("重启中", "Restarting"),
    restore: t("恢复中", "Restoring"),
    success: t("已完成", "Completed"),
    failed: t("未完成", "Failed"),
  };
  return (
    <div className="updates-grid">
      {confirmation && <ConfirmDialog title={t("更新与恢复", "Update & restore")}
        action={t("继续并重启", "Continue & restart")} close={() => setConfirmation(null)}
        onConfirm={() => executeOperation(confirmation.path)}>{confirmation.text}</ConfirmDialog>}
      {managed && (
        <p role="status">
          {t(
            "当前部署通过外部环境更新",
            "Updates are managed by your deployment",
          )}
        </p>
      )}
      {active && <UpdateJourney state={state} t={t} />}
      <div className="update-overview">
        <section className="panel settings-panel">
            <div className="section-heading">
              <h2>{t("正式版本", "Official releases")}</h2>
              <Button
                variant="tertiary"
                isIconOnly
                aria-label={t("检查更新", "Check for updates")}
                isDisabled={checking || active || submitting}
                onPress={check}
              >
                <RefreshCw size={16} className={checking ? "spin" : ""} />
              </Button>
            </div>
            <div className="version-display">
              <span className="subtle">{t("当前版本", "Installed")}</span>
              <strong>v{version || "—"}</strong>
            </div>
            <div className="version-next">
              <span>{t("最新正式版", "Latest release")}</span>
              <strong>{release?.version || "—"}</strong>
            </div>
            <Button
              fullWidth
              isDisabled={
                managed ||
                !release?.available ||
                active || submitting ||
                release?.version?.replace(/^v/, "") === version
              }
              onPress={() =>
                operation(
                  "/update",
                  t(
                    "备份后安装正式版本并重启？源码工作区不会被覆盖。",
                    "Back up, install this release and restart? Your source checkout will be preserved.",
                  ),
                )
              }
            >
              <Download size={16} />
              {t("更新并重启", "Update & restart")}
            </Button>
            {release && !release.available && (
              <p className="font-note">
                {t(
                  "暂无可安装的正式版本",
                  "No installable official release yet",
                )}
              </p>
            )}
            <div
              className={
                "update-status " + (state.stage === "failed" ? "failed" : "")
              }
              role="status"
            >
              {active ? (
                <LoaderCircle size={15} className="spin" />
              ) : (
                <span className="dot" />
              )}
              {stageNames[state.stage] || state.stage}
            </div>
            {state.stage === "failed" && <ErrorBox error={state.message} />}
            <ErrorBox error={error} />
          </section>
        <section className="panel settings-panel">
            <h2>
              <History size={18} />
              {t("还原点", "Restore points")}
            </h2>
            {!points.length ? (
              <p className="subtle">{t("暂无还原点", "No restore points")}</p>
            ) : (
              points
                .slice(restorePage * 3, restorePage * 3 + 3)
                .map((point) => (
                  <div className="restore-row" key={point.id}>
                    <div>
                      <strong>{point.version}</strong>
                      <span className="subtle">
                        {new Date(point.created_at).toLocaleString()}
                      </span>
                    </div>
                    <Button
                      variant="secondary"
                      size="sm"
                      isDisabled={managed || active || submitting}
                      onPress={() =>
                        operation(
                          "/restore/" + point.id + "?confirm=true",
                          t(
                            "恢复所选版本及依赖，并重启？",
                            "Restore the selected version and its dependencies, then restart?",
                          ),
                        )
                      }
                    >
                      {t("恢复", "Restore")}
                    </Button>
                  </div>
                ))
            )}
            {points.length > 3 && (
              <div className="row">
                <Button
                  variant="tertiary"
                  isDisabled={restorePage === 0}
                  onPress={() => setRestorePage(restorePage - 1)}
                >
                  {t("上一页", "Previous")}
                </Button>
                <span>
                  {restorePage + 1}/{Math.ceil(points.length / 3)}
                </span>
                <Button
                  variant="tertiary"
                  isDisabled={(restorePage + 1) * 3 >= points.length}
                  onPress={() => setRestorePage(restorePage + 1)}
                >
                  {t("下一页", "Next")}
                </Button>
              </div>
            )}
          </section>
      </div>
      <section className="panel changelog-panel">
          <div className="section-heading">
            <h2>{t("更新日志", "Changelog")}</h2>
            <span className="subtle">
              {release?.version || t("本地", "Local")}
            </span>
          </div>
          <div className="changelog">
            <Markdown>
              {localizedChangelog(release?.notes || "", lang, release?.version || version)
                || localizedChangelog(changelog, lang, release?.version || version)
                || t("暂无更新日志", "No release notes")}
            </Markdown>
          </div>
        </section>
    </div>
  );
}

function localizedChangelog(source: string, language: string, version: string) {
  if (!source) return "";
  const sections = source.split(/^##\s+/m).slice(1).map(section => {
    const newline = section.indexOf("\n");
    return { title: (newline < 0 ? section : section.slice(0, newline)).trim(),
      body: newline < 0 ? "" : section.slice(newline + 1).trim() };
  });
  const selected = (version
    ? sections.find(section => section.title.replace(/^v/, "") === version.replace(/^v/, ""))
    : sections.find(section => /^v?\d+\.\d+\.\d+$/.test(section.title)));
  const body = selected?.body || (sections.length ? "" : source);
  const localeHeadings = [...body.matchAll(/^###\s+(简体中文|中文|English)\s*$/gm)];
  if (!localeHeadings.length) return "";
  const wanted = language === "zh" ? new Set(["简体中文", "中文"]) : new Set(["English"]);
  const heading = localeHeadings.find(item => wanted.has(item[1]));
  if (!heading || heading.index === undefined) return "";
  const start = heading.index + heading[0].length;
  const next = localeHeadings.find(item => (item.index ?? -1) > heading.index!);
  return body.slice(start, next?.index ?? body.length).trim();
}


function UpdateJourney({state, t}: {state:any; t:(zh:string,en:string)=>string}) {
  const stages = ["backup", "download", "dependencies", "verify", "restart"];
  const current = stages.indexOf(state.stage);
  const byteProgress = state.bytes_total > 0 ? Math.min(1, state.bytes_downloaded / state.bytes_total) : 0;
  const ratio = state.stage === "download" && state.bytes_total > 0
    ? (stages.indexOf("download") + byteProgress) / stages.length
    : Math.max(0, current) / stages.length;
  const [scroll, setScroll] = useState(0);
  return <section className="update-journey" onScroll={event => setScroll(event.currentTarget.scrollTop)}
    aria-label={t("更新进度", "Update progress")}>
    <div className="update-journey-scene" style={{"--journey-scroll": `${scroll}px`, "--journey-progress": ratio} as CSSProperties}>
      <div className="journey-grid" aria-hidden="true" />
      <span className="journey-word journey-word-back" aria-hidden="true">CORTEX</span>
      <span className="journey-word journey-word-front" aria-hidden="true">C</span>
      <div className="journey-scan" aria-hidden="true" />
      <div className="journey-copy">
        <strong key={state.stage}>{stageNamesFor(state.stage, t)}</strong>
        <div className="journey-track" role="progressbar" aria-label={t("更新阶段", "Update stages")}
          aria-valuemin={0} aria-valuemax={stages.length} aria-valuenow={ratio * stages.length}
          aria-valuetext={stageNamesFor(state.stage, t)}><i /></div>
        <small>{state.stage === "dependencies"
          ? state.dependency_count === 0 ? t("依赖版本一致 · 跳过安装", "Dependencies match · install skipped")
            : t(`${state.dependency_count} 项新增或变化的依赖`, `${state.dependency_count} new or changed dependencies`)
          : state.stage === "download" && state.bytes_total > 0
            ? `${Math.round(byteProgress*100)}%`
            : t(`第 ${Math.max(1,current+1)} 步，共 ${stages.length} 步`, `Step ${Math.max(1,current+1)} of ${stages.length}`)}</small>
      </div>
      <div className="journey-steps" aria-hidden="true">{stages.map((stage,index) =>
        <span key={stage} className={index < current ? "done" : index === current ? "current" : ""}>{index+1}</span>)}</div>
    </div>
  </section>;
}

function stageNamesFor(stage:string,t:(zh:string,en:string)=>string) {
  const labels:Record<string,[string,string]> = {
    queued:["正在准备", "Preparing"], backup:["正在创建还原点", "Creating restore point"],
    download:["正在下载版本", "Downloading release"], dependencies:["正在处理依赖", "Preparing dependencies"],
    restore:["正在恢复版本", "Restoring release"],
    verify:["正在验证文件与运行环境", "Verifying files and runtime"], restart:["正在重启并连接服务", "Restarting and reconnecting"],
  };
  const label=labels[stage]||["正在更新", "Updating"];
  return t(...label);
}
