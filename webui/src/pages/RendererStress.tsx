import { useEffect, useRef, useState } from "react";
import { Activity, LoaderCircle, Play, RefreshCw, Cpu, Timer, Gauge, CircleAlert } from "lucide-react";
import { Button, Choice, ErrorBox, Field } from "../components/ui";
import { useApp } from "../app/context";
import { usePageMotion } from "../app/motion";
import { api } from "../lib/api";

function formatLatency(value: number | null | undefined) {
  if (value == null) return "—";
  return value >= 1000 ? `${(value / 1000).toFixed(2)} s` : `${value.toFixed(1)} ms`;
}

export default function RendererStress() {
  const { t } = useApp();
  const surface = useRef<HTMLElement>(null);
  usePageMotion(surface, 7, "renderer-stress");
  const [state, setState] = useState<any>({ status: "idle", logs: [] });
  const [error, setError] = useState("");
  const [starting, setStarting] = useState(false);
  const [options, setOptions] = useState({ requests: 100, workers: 4, renderer: "cairosvg", device: "cpu", preset: "balanced" });
  const [limits, setLimits] = useState({ workers: 16, renderers: ["cairosvg", "resvg", "chromium"] as string[], gpu: false });
  const logRef = useRef<HTMLDivElement>(null);
  const running = ["queued", "running"].includes(state.status);

  async function load() {
    const result = await api("/renderer-stress", undefined, "GET");
    setState(result);
    setError("");
  }

  useEffect(() => {
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const result = await api("/renderer-stress", undefined, "GET");
        if (stopped) return;
        setState(result);
        if (["queued", "running"].includes(result.status)) timer = setTimeout(poll, 250);
      } catch (e) {
        if (!stopped) setError((e as Error).message);
      }
    }
    void poll();
    api("/state", undefined, "GET").then((data) => {
      const workers = Math.max(1, Math.min(64, data.capabilities.recommended_concurrency || data.capabilities.cpu_cores || 4));
      const available = Object.entries(data.capabilities.renderers).filter(([, ok]) => ok).map(([name]) => name);
      setLimits({ workers: Math.max(workers, 1), renderers: available, gpu: !!data.capabilities.gpu.available });
      setOptions((previous) => ({ ...previous, workers, renderer: available.includes(previous.renderer) ? previous.renderer : (available[0] || "cairosvg") }));
    }).catch(() => {});
    return () => { stopped = true; clearTimeout(timer); };
  }, [state.status]);

  useEffect(() => {
    if (logRef.current) logRef.current.scrollTop = logRef.current.scrollHeight;
  }, [state.logs]);

  async function start() {
    setStarting(true);
    setError("");
    try {
      setState(await api("/renderer-stress", options, "POST"));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setStarting(false);
    }
  }

  return <>
    <div className="page-title"><div><span className="page-icon"><Activity size={21}/></span><h1>{t("渲染器压力测试", "Renderer stress test")}</h1></div></div>
    <section ref={surface} className="renderer-stress-page">
      <div className="renderer-stress-layout">
      <div className="panel renderer-stress-intro">
        <div className="renderer-stress-heading"><h2>{t("渲染负载测试", "Renderer load test")}</h2><span className={`renderer-state-pill is-${state.status}`}><i/>{state.status === "complete" ? t("已完成", "Complete") : state.status === "failed" ? t("失败", "Failed") : running ? t("运行中", "Running") : t("就绪", "Ready")}</span></div>
        <div className="renderer-test-options">
          <Field label={t("请求次数", "Requests")} type="number" min={1} max={10000} value={options.requests} disabled={running || starting} onChange={(value) => setOptions({ ...options, requests: Math.max(1, Math.min(10000, Number(value) || 1)) })}/>
          <Field label={t("并发数", "Workers")} type="number" min={1} max={64} value={options.workers} disabled={running || starting} onChange={(value) => setOptions({ ...options, workers: Math.max(1, Math.min(64, Number(value) || 1)) })}/>
          <Choice label={t("渲染器", "Renderer")} value={options.renderer} disabled={running || starting} onChange={(renderer) => setOptions({ ...options, renderer, device: renderer === "chromium" ? options.device : "cpu" })} options={limits.renderers.map((name) => [name, name])}/>
          <Choice label={t("执行设备", "Device")} value={options.device} disabled={running || starting || options.renderer !== "chromium"} onChange={(device) => setOptions({ ...options, device })} options={[["cpu", "CPU"], ...(limits.gpu ? [["gpu", "GPU"] as [string, string]] : [])]}/>
          <Choice label={t("图片质量", "Image quality")} value={options.preset} disabled={running || starting} onChange={(preset) => setOptions({ ...options, preset })} options={[["performance", t("快速", "Performance")], ["balanced", t("均衡", "Balanced")], ["quality", t("高质量", "Quality")]]}/>
        </div>
        <div className="renderer-actions">
          <Button isDisabled={running || starting || !limits.renderers.includes(options.renderer)} onPress={start}><Play size={16}/>{running ? t("测试进行中", "Test running") : starting ? t("正在启动…", "Starting…") : t("开始测试", "Start test")}</Button>
          <Button variant="tertiary" isDisabled={running || starting} onPress={() => { void load().catch(e => setError(e.message)); }}><RefreshCw size={16}/>{t("刷新", "Refresh")}</Button>
        </div>
        <div className="renderer-progress" role="status" aria-live="polite">
          <div className="renderer-progress-heading"><strong>{state.current || (running ? t("测试进行中", "Test running") : t("等待启动测试", "Ready when you are"))}</strong><span>{state.total ? `${state.progress} / ${state.total}` : ""}</span></div>
          <progress max={state.total || 1} value={state.progress || 0}/>
          <div className="renderer-live-metrics"><span><Gauge size={15}/><b>{state.requests ? ((state.requests || 0) / Math.max(state.elapsed || 0, .1)).toFixed(1) : "—"}</b> req/s</span><span><Timer size={15}/><b>{state.elapsed || 0}</b> s</span><span className={state.live_errors ? "has-errors" : ""}><CircleAlert size={15}/><b>{state.live_errors || 0}</b> {t("错误", "errors")}</span></div>
        </div>
      </div>
      <div className="renderer-side">
        <div className="panel renderer-runtime-card"><div className="renderer-side-title"><Cpu size={17}/><strong>{t("实时占用", "Live usage")}</strong></div><div className="renderer-usage"><span>{t("CPU", "CPU")}</span><div><i style={{width:`${state.cpu_percent || 0}%`}}/></div><b>{state.cpu_percent ?? 0}%</b></div><div className="renderer-usage"><span>{t("内存", "Memory")}</span><div><i style={{width:`${Math.min(100,((state.memory_mb || 0) / 2048) * 100)}%`}}/></div><b>{state.memory_mb == null ? "—" : `${state.memory_mb} MB`}</b></div><div className="renderer-usage"><span>{t("GPU", "GPU")}</span><div><i style={{width:`${state.gpu_percent ?? 0}%`}}/></div><b>{state.gpu_percent == null ? "—" : `${state.gpu_percent}%`}</b></div><p className="renderer-usage-caption">{t("GPU 占用取决于驱动是否提供指标。", "GPU usage depends on driver telemetry support.")}</p></div>
        <div className="panel renderer-runtime-card renderer-config-card"><div className="renderer-side-title"><Activity size={17}/><strong>{t("本次配置", "Run configuration")}</strong></div><div className="renderer-runtime-row"><span>{t("渲染器", "Renderer")}</span><b>{options.renderer}</b></div><div className="renderer-runtime-row"><span>{t("设备", "Device")}</span><b>{options.renderer === "chromium" ? options.device.toUpperCase() : "CPU"}</b></div><div className="renderer-runtime-row"><span>{t("画质", "Quality")}</span><b>{options.preset === "performance" ? t("快速", "Fast") : options.preset === "quality" ? t("高质量", "High") : t("均衡", "Balanced")}</b></div></div>
      </div>
      </div>
      {state.report && <section className="panel renderer-stress-results">
        <header className="report-heading"><div><span>{t("本次压测", "LATEST RUN")}</span><h2>{state.report.configuration.renderer} · {state.report.configuration.workers} {t("并发", "workers")}</h2></div><span className="report-result-mark"><i/>{t("完成", "Complete")}</span></header>
        <div className="report-metrics">
          <div><span>{t("请求数", "Requests")}</span><strong>{state.report.runs[0]?.attempted ?? state.report.runs[0]?.samples ?? 0}<small> / {state.report.configuration.requests ?? state.report.runs[0]?.attempted ?? state.report.runs[0]?.samples ?? 0}</small></strong><small className="report-submetric">{t("成功", "Succeeded")} {state.report.runs[0]?.samples ?? 0} · {t("失败", "Failed")} {Object.values(state.report.runs[0]?.errors || {}).reduce((sum: number, count: any) => sum + count, 0)}</small></div>
          <div><span>{t("吞吐", "Throughput")}</span><strong>{state.report.runs[0]?.throughput_per_second ?? 0}<small> req/s</small></strong></div>
          <div><span>{t("成功率", "Success")}</span><strong>{state.report.runs[0]?.success_rate_percent ?? 0}<small>%</small></strong></div>
          <div><span>{t("平均延迟", "Avg latency")}</span><strong>{formatLatency(state.report.runs[0]?.latency_ms.average)}</strong></div>
          <div><span>P95</span><strong>{formatLatency(state.report.runs[0]?.latency_ms.p95_worst_worker)}</strong></div>
        </div>
        <div className="report-detail-row"><span>{t("设备", "Device")} <b>{state.report.configuration.device.toUpperCase()}</b></span><span>{t("画质", "Quality")} <b>{state.report.configuration.preset}</b></span><span>{t("耗时", "Elapsed")} <b>{state.report.runs[0]?.elapsed_seconds} s</b></span></div>
        <details className="report-engines"><summary>{t("渲染器环境", "Renderer availability")}</summary><div>{Object.entries(state.report.renderers).map(([name, result]: [string, any]) => <span key={name} className={result.usable ? "is-ready" : ""}><i/>{name}<b>{result.tested ? result.usable ? t("通过", "Passed") : t("失败", "Failed") : result.installed ? t("可用", "Installed") : t("未安装", "Missing")}</b></span>)}</div></details>
      </section>}
      <div className="panel renderer-stress-logs">
        <div className="section-heading"><h2>{t("实时日志", "Live log")}</h2>{state.logs?.length > 0 && <span className="subtle">{state.logs.length} {t("条", "entries")}</span>}</div>
        <div className="renderer-log-output" ref={logRef} role="log" aria-live="polite" aria-relevant="additions">
          {state.logs?.length ? state.logs.map((entry: any, index: number) => <p key={`${entry.time}-${index}`}><time>{new Date(entry.time * 1000).toLocaleTimeString()}</time><span>{entry.message}</span></p>) : <p className="subtle">{t("测试启动后，日志会显示在这里。", "Test logs will appear here after the run starts.")}</p>}
          {running && <p><LoaderCircle className="spin" size={14}/>{t("正在测试…", "Testing…")}</p>}
        </div>
      </div>
      <ErrorBox error={error || (state.status === "failed" ? state.error : "")}/>
    </section>
  </>;
}
