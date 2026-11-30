import { useEffect, useState } from "react";
import { Card } from "@heroui/react";
import { useNavigate } from "react-router-dom";
import {
  ChartNoAxesCombined,
  History,
  RefreshCw,
  ChevronLeft,
  ChevronRight,
  Filter,
  Hash,
  CircleCheck,
  Timer,
  ShieldAlert,
  ChartColumn,
  ChartArea,
} from "lucide-react";
import { useApp } from "../app/context";
import { DataPager } from "../components/DataPager";
import { api } from "../lib/api";
import { Button, Choice, Field, ErrorBox } from "../components/ui";
type Filters = {
  range: string;
  platform: string;
  key_id: string;
  status: string;
  ip: string;
  path: string;
  start: string;
  end: string;
};
const defaults: Filters = {
  range: "24",
  platform: "",
  key_id: "",
  status: "",
  ip: "",
  path: "",
  start: "",
  end: "",
};
function readFilters(): Filters {
  try {
    return {
      ...defaults,
      ...JSON.parse(sessionStorage.getItem("cortex.usageFilters") || "{}"),
    };
  } catch {
    return defaults;
  }
}
export default function Activity({ records = false }: { records?: boolean }) {
  const { t, lang } = useApp();
  const navigate = useNavigate();
  const [filters, setFilters] = useState<Filters>(readFilters);
  const [applied, setApplied] = useState(filters);
  const [expanded, setExpanded] = useState(false);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [chartMode, setChartMode] = useState<"area" | "bar">("area");
  const [pageSize, setPageSize] = useState(20);
  const [page, setPage] = useState(1);
  const [refresh, setRefresh] = useState(0);
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [bounds, setBounds] = useState<[number, number]>([0, 0]);
  const [updated, setUpdated] = useState<Date | null>(null);
  const locale = lang === "zh" ? "zh-CN" : "en";
  useEffect(() => {
    const controller = new AbortController();
    const end =
      applied.range === "custom"
        ? new Date(applied.end).getTime() / 1000
        : Date.now() / 1000;
    const start =
      applied.range === "custom"
        ? new Date(applied.start).getTime() / 1000
        : end - Number(applied.range) * 3600;
    if (
      !Number.isFinite(start) ||
      !Number.isFinite(end) ||
      start >= end ||
      end - start > 30 * 86400
    ) {
      setError(
        t(
          "请选择 30 天以内的有效时间范围",
          "Choose a valid range within 30 days",
        ),
      );
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    const params = new URLSearchParams({
      start: String(start),
      end: String(end),
      page: String(page),
      page_size: String(pageSize),
      platform: applied.platform,
      key_id: applied.key_id,
      status: applied.status,
      ip: applied.ip.trim(),
      path: applied.path.trim(),
    });
    api("/usage?" + params, undefined, "GET", controller.signal)
      .then((result) => {
        if (controller.signal.aborted) return;
        setData(result);
        setBounds([start, end]);
        setUpdated(new Date());
      })
      .catch((e) => {
        if (!controller.signal.aborted) setError(e.message);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [applied, page, pageSize, refresh]);
  function apply() {
    setApplied({ ...filters });
    setPage(1);
    sessionStorage.setItem("cortex.usageFilters", JSON.stringify(filters));
  }
  const change = (key: keyof Filters, value: string) =>
    setFilters((previous) => ({ ...previous, [key]: value }));
  const options = (
    empty: string,
    values: [string, string][],
  ): [string, string][] => [["any", empty], ...values];
  const selected = (v: string) => v || "any";
  const normalized = (v: string) => (v === "any" ? "" : v);
  const summary = data?.summary;
  const title = records
    ? t("使用记录", "Usage history")
    : t("调用统计", "Analytics");
  const Icon = records ? History : ChartNoAxesCombined;
  const keyOptions: [string, string][] = (data?.keys || []).map((key: any) => [
    key.id,
    key.name === "Local"
      ? t("本机", "Local")
      : key.name === "Anonymous"
        ? t("未认证", "Unauthenticated")
        : key.name,
  ]);
  const keyName = (name: string) =>
    name === "Local"
      ? t("本机", "Local")
      : name === "Anonymous"
        ? t("未认证", "Unauthenticated")
        : name;
  return (
    <div
      className={
        "data-workspace " + (records ? "logs-workspace" : "analytics-workspace")
      }
    >
      <div className="page-title">
        <div>
          <span className="page-icon">
            <Icon size={21} />
          </span>
          <h1>{title}</h1>
        </div>
        <div className="row">
          {!records && (
            <Button
              variant="secondary"
              onPress={() => setFiltersOpen((v) => !v)}
              aria-expanded={filtersOpen}
            >
              <Filter size={14} />
              {t("筛选", "Filters")}
            </Button>
          )}
          <Button
            variant="secondary"
            isDisabled={loading}
            onPress={() => setRefresh((n) => n + 1)}
          >
            <RefreshCw size={15} className={loading ? "spin" : ""} />
            {t("刷新", "Refresh")}
          </Button>
        </div>
      </div>
      {(records || filtersOpen) && (
        <section
          className={
            "panel filter-panel " +
            (expanded || filters.range === "custom" ? "filters-expanded" : "")
          }
        >
          <div className="filter-fields log-filter-fields">
            <div className="filter-item filter-primary">
              <Choice
                label={t("时间", "Time")}
                value={filters.range}
                onChange={(v) => change("range", v)}
                options={[
                  ["1", t("最近 1 小时", "Last hour")],
                  ["24", t("最近 24 小时", "Last 24 hours")],
                  ["168", t("最近 7 天", "Last 7 days")],
                  ["720", t("最近 30 天", "Last 30 days")],
                  ["custom", t("自定义", "Custom")],
                ]}
              />
            </div>
            <div className="filter-item filter-primary">
              <Choice
                label={t("平台", "Platform")}
                value={selected(filters.platform)}
                onChange={(v) => change("platform", normalized(v))}
                options={options(t("全部平台", "All platforms"), [
                  ["douyin", "Douyin"],
                  ["bilibili", "Bilibili"],
                  ["github", "GitHub"],
                  ["other", t("其他", "Other")],
                ])}
              />
            </div>
            <div className="filter-item filter-secondary">
              <Choice
                label={t("API 密钥", "API key")}
                value={selected(filters.key_id)}
                onChange={(v) => change("key_id", normalized(v))}
                options={options(t("全部密钥", "All keys"), keyOptions)}
              />
            </div>
            <div className="filter-item filter-secondary">
              <Choice
                label={t("结果", "Result")}
                value={selected(filters.status)}
                onChange={(v) => change("status", normalized(v))}
                options={options(t("全部结果", "All results"), [
                  ["success", t("成功", "Success")],
                  ["error", t("错误（含限流）", "Errors incl. limits")],
                  ["limited", t("限流", "Rate limited")],
                ])}
              />
            </div>
            <div className="filter-item filter-extra">
              <Field
                label={t("调用 IP", "Client IP")}
                value={filters.ip}
                onChange={(v) => change("ip", v)}
                placeholder={t("精确匹配", "Exact match")}
              />
            </div>
            <div className="filter-item filter-extra">
              <Field
                label={t("接口路径", "Endpoint path")}
                value={filters.path}
                onChange={(v) => change("path", v)}
                placeholder="/api/v1/…"
              />
            </div>
            {filters.range === "custom" && (
              <>
                <Field
                  label={t("开始时间", "From")}
                  type="datetime-local"
                  value={filters.start}
                  onChange={(v) => change("start", v)}
                />
                <Field
                  label={t("结束时间", "To")}
                  type="datetime-local"
                  value={filters.end}
                  onChange={(v) => change("end", v)}
                />
              </>
            )}
          </div>
          <div className="filter-actions">
            <div className="filter-stat-chips">
              <span>
                {t("调用", "Requests")} <strong>{summary?.total ?? "—"}</strong>
              </span>
              <span>
                {t("成功", "Success")}{" "}
                <strong>{summary?.success ?? "—"}</strong>
              </span>
              <span>
                {t("错误", "Errors")} <strong>{summary?.errors ?? "—"}</strong>
              </span>
            </div>
            <div className="row">
              <Button
                className="more-filters"
                variant="tertiary"
                aria-expanded={expanded}
                onPress={() => setExpanded((v) => !v)}
              >
                {expanded ? t("收起", "Less") : t("展开", "More")}
              </Button>
              <Button
                variant="tertiary"
                onPress={() => {
                  setFilters(defaults);
                  setApplied(defaults);
                  setPage(1);
                  sessionStorage.removeItem("cortex.usageFilters");
                }}
              >
                {t("重置", "Reset")}
              </Button>
              <Button isDisabled={loading} onPress={apply}>
                {t("筛选", "Apply")}
              </Button>
            </div>
          </div>
        </section>
      )}
      <ErrorBox error={error} />
      {error && data && (
        <p className="field-hint" role="status">
          {t(
            "筛选未更新，以下为上次成功加载的数据。",
            "Filters were not applied; showing the last successfully loaded results.",
          )}
        </p>
      )}
      <div
        className={"activity-content " + (loading ? "is-loading" : "")}
        aria-busy={loading}
      >
        {!data ? (
          <div className="data-empty">
            {loading
              ? t("正在加载", "Loading")
              : t("加载失败，请重试", "Unable to load; retry")}
          </div>
        ) : (
          <>
            <div className="data-meta">
              <span>
                {new Date(bounds[0] * 1000).toLocaleString(locale)} —{" "}
                {new Date(bounds[1] * 1000).toLocaleString(locale)}
              </span>
              <span>
                {loading
                  ? t("更新中…", "Updating…")
                  : `${t("更新于", "Updated")} ${updated?.toLocaleTimeString(locale)}`}
              </span>
            </div>
            {!records && (
              <>
                <div className="metric-grid">
                  {[
                    [
                      t("总调用", "Requests"),
                      summary.total.toLocaleString(locale),
                    ],
                    [
                      t("成功率", "Success rate"),
                      summary.total
                        ? ((summary.success / summary.total) * 100).toFixed(1) +
                          "%"
                        : "—",
                    ],
                    [
                      t("平均响应", "Average response"),
                      summary.total
                        ? Math.round(summary.average_ms).toLocaleString(
                            locale,
                          ) + " ms"
                        : "—",
                    ],
                    [
                      t("限流请求", "Rate limited"),
                      summary.limited.toLocaleString(locale),
                    ],
                  ].map(([label, value], index) => (
                    <Card className="panel metric-card" key={label}>
                      <span>
                        <i className={"metric-symbol metric-symbol-" + index}>
                          {index === 0 ? (
                            <Hash size={15} />
                          ) : index === 1 ? (
                            <CircleCheck size={15} />
                          ) : index === 2 ? (
                            <Timer size={15} />
                          ) : (
                            <ShieldAlert size={15} />
                          )}
                        </i>
                        {label}
                      </span>
                      <strong>{value}</strong>
                    </Card>
                  ))}
                </div>
                <div className="health-strip">
                  <span>
                    <CircleCheck size={14} />
                    {t("响应概览", "Response overview")}
                  </span>
                  <span>
                    {t("成功", "Success")} <strong>{summary.success}</strong>
                  </span>
                  <span>
                    {t("错误", "Errors")} <strong>{summary.errors}</strong>
                  </span>
                  <span>
                    {t("平均响应", "Average response")}{" "}
                    <strong>{Math.round(summary.average_ms)} ms</strong>
                  </span>
                  <Button
                    variant="tertiary"
                    size="sm"
                    onPress={() => navigate("/usage")}
                  >
                    {t("使用记录", "Usage history")}
                    <ChevronRight size={13} />
                  </Button>
                </div>
                <div className="chart-grid">
                  <section className="panel chart-panel trend-panel">
                    <div className="section-heading">
                      <h2>{t("调用趋势", "Request trend")}</h2>
                      <div className="chart-heading-actions">
                        <span className="field-hint">
                          {data.bucket_seconds === 3600
                            ? t("按小时 · 次", "Hourly · requests")
                            : t("按天 · 次", "Daily · requests")}
                        </span>
                        <div className="chart-mode-switch">
                          <Button
                            size="sm"
                            variant={
                              chartMode === "bar" ? "secondary" : "tertiary"
                            }
                            aria-pressed={chartMode === "bar"}
                            onPress={() => setChartMode("bar")}
                          >
                            <ChartColumn size={13} />
                            {t("柱状图", "Bar")}
                          </Button>
                          <Button
                            size="sm"
                            variant={
                              chartMode === "area" ? "secondary" : "tertiary"
                            }
                            aria-pressed={chartMode === "area"}
                            onPress={() => setChartMode("area")}
                          >
                            <ChartArea size={13} />
                            {t("面积图", "Area")}
                          </Button>
                        </div>
                      </div>
                    </div>
                    <Trend
                      points={data.trend}
                      bounds={bounds}
                      bucket={data.bucket_seconds}
                      label={t("总调用", "Requests")}
                      locale={locale}
                      mode={chartMode}
                    />
                  </section>
                  <section className="panel chart-panel">
                    <h2>{t("平台分布", "Platforms")}</h2>
                    <div className="platform-bars">
                      {data.platforms.length ? (
                        data.platforms.map((item: any) => (
                          <button
                            key={item.platform}
                            onClick={() => {
                              const next = {
                                ...applied,
                                platform: item.platform,
                              };
                              setFilters(next);
                              setApplied(next);
                              setPage(1);
                              sessionStorage.setItem(
                                "cortex.usageFilters",
                                JSON.stringify(next),
                              );
                            }}
                          >
                            <span>
                              {item.platform === "other"
                                ? t("其他", "Other")
                                : item.platform}
                            </span>
                            <span className="bar-track">
                              <span
                                style={{
                                  width: `${(item.total / Math.max(...data.platforms.map((p: any) => p.total))) * 100}%`,
                                }}
                              />
                            </span>
                            <strong>{item.total}</strong>
                          </button>
                        ))
                      ) : (
                        <div className="data-empty">
                          {t("暂无调用", "No requests")}
                        </div>
                      )}
                    </div>
                  </section>
                  <section className="panel chart-panel">
                    <h2>{t("响应结果", "Results")}</h2>
                    <div className="result-chart">
                      <svg
                        viewBox="0 0 120 120"
                        role="img"
                        aria-label={`${summary.success} ${t("成功", "success")}, ${summary.errors} ${t("错误", "errors")}`}
                      >
                        <circle
                          cx="60"
                          cy="60"
                          r="43"
                          fill="none"
                          stroke="var(--surface-secondary)"
                          strokeWidth="13"
                        />
                        {summary.total > 0 && (
                          <>
                            <circle
                              cx="60"
                              cy="60"
                              r="43"
                              fill="none"
                              stroke="#8cbdf7"
                              strokeWidth="13"
                              pathLength="100"
                              strokeDasharray={`${(summary.success / summary.total) * 100} 100`}
                              transform="rotate(-90 60 60)"
                            />
                            <circle
                              cx="60"
                              cy="60"
                              r="43"
                              fill="none"
                              stroke="#e9a0a0"
                              strokeWidth="13"
                              pathLength="100"
                              strokeDasharray={`${(summary.errors / summary.total) * 100} 100`}
                              strokeDashoffset={
                                (-summary.success / summary.total) * 100
                              }
                              transform="rotate(-90 60 60)"
                            />
                          </>
                        )}
                        <text
                          x="60"
                          y="64"
                          textAnchor="middle"
                          fill="currentColor"
                          fontSize="19"
                          fontWeight="600"
                        >
                          {summary.total
                            ? Math.round(
                                (summary.success / summary.total) * 100,
                              ) + "%"
                            : "—"}
                        </text>
                      </svg>
                      <div className="chart-legend">
                        <span>
                          <i style={{ background: "#8cbdf7" }} />
                          {t("成功", "Success")}
                          <strong>{summary.success}</strong>
                        </span>
                        <span>
                          <i style={{ background: "#e9a0a0" }} />
                          {t("错误", "Errors")}
                          <strong>{summary.errors}</strong>
                        </span>
                      </div>
                    </div>
                  </section>
                </div>
              </>
            )}
            {records && (
              <section className="history-panel">
                <div className="section-heading">
                  <h2>
                    {records
                      ? t("调用明细", "Request details")
                      : t("最近调用", "Recent requests")}
                  </h2>
                  <div className="row">
                    <span className="field-hint">
                      {summary.total.toLocaleString(locale)}{" "}
                      {t("条", "requests")}
                    </span>
                    {!records && (
                      <Button
                        variant="tertiary"
                        size="sm"
                        onPress={() => navigate("/usage")}
                      >
                        {t("查看全部", "View all")}
                        <ChevronRight size={14} />
                      </Button>
                    )}
                  </div>
                </div>
                <div className="table-scroll">
                  <table className="data-table">
                    <thead>
                      <tr>
                        {[
                          t("时间", "Time"),
                          t("API 密钥", "API key"),
                          t("平台 / 接口", "Platform / endpoint"),
                          t("调用 IP", "Client IP"),
                          t("状态", "Status"),
                          t("响应时间", "Response time"),
                        ].map((label) => (
                          <th key={label}>{label}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {data.rows.map((row: any) => (
                        <tr key={row.id}>
                          <td className="nowrap">
                            <strong>
                              {new Date(row.at * 1000).toLocaleDateString(
                                locale,
                              )}
                            </strong>
                            <small>
                              {new Date(row.at * 1000).toLocaleTimeString(
                                locale,
                              )}
                            </small>
                          </td>
                          <td>
                            <span className="key-name-tag">
                              {keyName(row.key_name)}
                            </span>
                            {!["local", "anonymous"].includes(row.key_id) && (
                              <small>{row.key_id.slice(0, 10)}</small>
                            )}
                          </td>
                          <td>
                            <span
                              className={
                                "platform-tag platform-" + row.platform
                              }
                            >
                              {row.platform === "other"
                                ? t("其他", "Other")
                                : row.platform === "bilibili"
                                  ? "Bilibili"
                                  : row.platform === "douyin"
                                    ? "Douyin"
                                    : "GitHub"}
                            </span>
                            <small>
                              {row.method} {row.path}
                            </small>
                          </td>
                          <td className="mono">{row.ip}</td>
                          <td>
                            <span
                              className={
                                "status-label " +
                                (row.status < 400
                                  ? "ok"
                                  : row.status === 429
                                    ? "warn"
                                    : "bad")
                              }
                            >
                              {row.status}
                            </span>
                          </td>
                          <td className="numeric">
                            <span
                              className={
                                "latency-value " +
                                (row.status < 400 ? "" : "latency-error")
                              }
                            >
                              {row.duration_ms.toLocaleString(locale, {
                                maximumFractionDigits: 1,
                              })}{" "}
                              ms
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {!data.rows.length && (
                    <div className="data-empty">
                      {t("没有符合条件的记录", "No matching requests")}
                    </div>
                  )}
                </div>
                <DataPager
                  page={page}
                  pageSize={pageSize}
                  total={summary.total}
                  busy={loading}
                  onPage={setPage}
                  onSize={(size) => {
                    setPageSize(size);
                    setPage(1);
                  }}
                />
              </section>
            )}
          </>
        )}
      </div>
    </div>
  );
}
function Trend({
  points,
  bounds,
  bucket,
  label,
  locale,
  mode,
}: {
  points: any[];
  bounds: [number, number];
  bucket: number;
  label: string;
  locale: string;
  mode: "area" | "bar";
}) {
  const slots: any[] = [];
  const values = new Map(points.map((point) => [point.at, point.total]));
  for (
    let at = Math.floor(bounds[0] / bucket) * bucket;
    at <= bounds[1];
    at += bucket
  )
    slots.push({ at, total: values.get(at) || 0 });
  const max = Math.max(2, ...slots.map((point) => point.total));
  const x = (i: number) => 38 + (i / Math.max(1, slots.length - 1)) * 604;
  const y = (v: number) => 150 - (v / max) * 120;
  const line = slots.map((point, i) => `${x(i)},${y(point.total)}`).join(" ");
  return (
    <svg
      className="trend-chart"
      viewBox="0 0 670 190"
      preserveAspectRatio="none"
      role="img"
      aria-label={label}
    >
      <title>{label}</title>
      {[0, 0.5, 1].map((ratio) => (
        <g key={ratio}>
          <line
            x1="38"
            x2="642"
            y1={y(max * ratio)}
            y2={y(max * ratio)}
            stroke="var(--border)"
            strokeDasharray="4 5"
          />
          <text
            x="29"
            y={y(max * ratio) + 4}
            textAnchor="end"
            fill="var(--muted)"
            fontSize="11"
          >
            {Math.round(max * ratio)}
          </text>
        </g>
      ))}
      {mode === "area" ? (
        <>
          {" "}
          <polygon
            points={`38,150 ${line} 642,150`}
            fill="var(--accent)"
            opacity="0.09"
          />
          <polyline
            points={line}
            fill="none"
            stroke="var(--accent)"
            strokeWidth="2.5"
            strokeLinejoin="round"
          />
          {slots.map((point, i) => (
            <circle
              key={point.at}
              cx={x(i)}
              cy={y(point.total)}
              r="4"
              fill="var(--accent)"
              opacity={point.total ? 1 : 0.15}
            >
              <title>
                {new Date(point.at * 1000).toLocaleString(locale)} ·{" "}
                {point.total} {label}
              </title>
            </circle>
          ))}
        </>
      ) : (
        slots.map((point, i) => (
          <rect
            key={point.at}
            x={x(i) - Math.min(14, 250 / slots.length)}
            y={y(point.total)}
            width={Math.min(28, 500 / slots.length)}
            height={150 - y(point.total)}
            fill="var(--accent)"
            opacity="0.8"
            rx="2"
          >
            <title>
              {new Date(point.at * 1000).toLocaleString(locale)} · {point.total}{" "}
              {label}
            </title>
          </rect>
        ))
      )}
      {[0, Math.floor(slots.length / 2), slots.length - 1].map(
        (i, j) =>
          slots[i] && (
            <text
              key={j}
              x={x(i)}
              y="177"
              textAnchor={j === 0 ? "start" : j === 2 ? "end" : "middle"}
              fill="var(--muted)"
              fontSize="11"
            >
              {new Date(slots[i].at * 1000).toLocaleString(
                locale,
                bucket === 3600
                  ? { hour: "2-digit", minute: "2-digit" }
                  : { month: "short", day: "numeric" },
              )}
            </text>
          ),
      )}
    </svg>
  );
}
