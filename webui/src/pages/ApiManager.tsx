import { Modal } from "@heroui/react";
import { useEffect, useState } from "react";
import {
  KeyRound,
  Plus,
  Pencil,
  Trash2,
  Save,
  X,
  SlidersHorizontal,
  RefreshCw,
  Search,
} from "lucide-react";
import { useApp } from "../app/context";
import { DataPager } from "../components/DataPager";
import { api } from "../lib/api";
import {
  Button,
  Field,
  Choice,
  Toggle,
  CopyButton,
  ErrorBox,
  ConfirmDialog,
} from "../components/ui";
type Key = {
  id?: string;
  name: string;
  scope: string;
  requests_per_minute: number;
  max_concurrency: number;
  enabled: boolean;
  created_at?: number;
};
const fresh = (): Key => ({
  name: "",
  scope: "all",
  requests_per_minute: 60,
  max_concurrency: 2,
  enabled: true,
});
export default function ApiManager() {
  const { t, message } = useApp();
  const [keys, setKeys] = useState<Key[]>([]);
  const [policy, setPolicy] = useState<{
    enabled: boolean;
    max_concurrency: number;
  } | null>(null);
  const [query, setQuery] = useState("");
  const [scope, setScope] = useState("all");
  const [status, setStatus] = useState("all");
  const [pageNumber, setPageNumber] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [policyOpen, setPolicyOpen] = useState(false);
  const [policyDraft, setPolicyDraft] = useState<{
    enabled: boolean;
    max_concurrency: number;
  } | null>(null);
  const [draft, setDraft] = useState<Key | null>(null);
  const [revoke, setRevoke] = useState<Key | null>(null);
  const [secret, setSecret] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function load() {
    try {
      const [items, settings] = await Promise.all([
        api("/keys"),
        api("/api-policy"),
      ]);
      setKeys(items);
      setPolicy(settings);
      setError("");
    } catch (e) {
      setError((e as Error).message);
    }
  }
  useEffect(() => {
    load();
  }, []);
  async function saveKey() {
    if (!draft) return;
    setBusy(true);
    try {
      const { id, created_at: _, ...payload } = draft;
      const result = await api(
        id ? "/keys/" + id : "/keys",
        payload,
        id ? "PUT" : "POST",
      );
      if (result.key) setSecret(result.key);
      setDraft(null);
      await load();
      message(t("API 配置已保存", "API configuration saved"));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  function change(field: keyof Key, value: string | number | boolean) {
    setDraft((d) => (d ? { ...d, [field]: value } : d));
  }
  const filtered = keys.filter(
    (key) =>
      (!query || key.name.toLowerCase().includes(query.toLowerCase())) &&
      (scope === "all" ||
        key.scope === (scope === "all-only" ? "all" : scope)) &&
      (status === "all" || key.enabled === (status === "enabled")),
  );
  const shown = filtered.slice(
    (pageNumber - 1) * pageSize,
    pageNumber * pageSize,
  );
  useEffect(() => {
    setPageNumber(1);
  }, [query, scope, status, pageSize]);
  useEffect(() => {
    setPageNumber((n) =>
      Math.min(n, Math.max(1, Math.ceil(filtered.length / pageSize))),
    );
  }, [filtered.length, pageSize]);
  return (
    <div className="data-workspace keys-workspace">
      {revoke && <ConfirmDialog title={t("撤销密钥", "Revoke key")} action={t("撤销", "Revoke")}
        close={() => setRevoke(null)} onConfirm={async () => {
          await api("/keys/" + revoke.id, {}, "DELETE");
          if (draft?.id === revoke.id) setDraft(null);
          await load();
          message(t("密钥已撤销", "Key revoked"));
        }}>{t(`撤销「${revoke.name}」后无法恢复。`, `Revoking “${revoke.name}” cannot be undone.`)}</ConfirmDialog>}
      <div className="page-title" data-tour="api-management">
        <div>
          <span className="page-icon">
            <KeyRound size={21} />
          </span>
          <h1>{t("API 管理", "API management")}</h1>
        </div>
        <div className="row">
          <span className="policy-badge">
            <span className={"dot " + (policy?.enabled ? "" : "muted-dot")} />
            {policy?.enabled
              ? t("对外 API 已开启", "External API enabled")
              : t("仅本机", "Local only")}
          </span>
          <Button
            variant="secondary"
            onPress={() => {
              setPolicyDraft(policy);
              setPolicyOpen(true);
            }}
            isDisabled={!policy}
          >
            <SlidersHorizontal size={15} />
            {t("访问设置", "Access settings")}
          </Button>
          <Button onPress={() => setDraft(fresh())}>
            <Plus size={15} />
            {t("添加密钥", "Add key")}
          </Button>
        </div>
      </div>
      <ErrorBox error={error} />
      <div className="management-layout">
        <div className="management-main">
          {secret && (
            <section className="panel key-reveal">
              <div className="section-heading">
                <h3>
                  {t("密钥仅显示一次，请保存", "Save your key — shown once")}
                </h3>
                <Button
                  variant="tertiary"
                  isIconOnly
                  aria-label={t("隐藏密钥", "Hide key")}
                  onPress={() => setSecret("")}
                >
                  <X size={16} />
                </Button>
              </div>
              <code>{secret}</code>
              <CopyButton value={secret} />
            </section>
          )}
          <section className="key-list">
            <div className="data-filter-toolbar key-filter-toolbar">
              <div className="search-field">
                <Search size={15} />
                <Field
                  label={t("搜索密钥", "Search keys")}
                  value={query}
                  onChange={setQuery}
                  placeholder={t("搜索密钥名称", "Search key name")}
                />
              </div>
              <Choice
                label={t("平台权限", "Platform scope")}
                value={scope}
                onChange={setScope}
                options={[
                  ["all", t("全部权限", "All scopes")],
                  ["all-only", "All"],
                  ["douyin", "Douyin"],
                  ["bilibili", "Bilibili"],
                  ["github", "GitHub"],
                ]}
              />
              <Choice
                label={t("状态", "Status")}
                value={status}
                onChange={setStatus}
                options={[
                  ["all", t("全部状态", "All statuses")],
                  ["enabled", t("启用", "Enabled")],
                  ["disabled", t("停用", "Disabled")],
                ]}
              />
              <div className="row">
                <Button
                  variant="tertiary"
                  size="sm"
                  onPress={() => {
                    setQuery("");
                    setScope("all");
                    setStatus("all");
                  }}
                >
                  {t("重置", "Reset")}
                </Button>
                <Button variant="secondary" size="sm" onPress={load}>
                  <RefreshCw size={14} />
                  {t("刷新", "Refresh")}
                </Button>
              </div>
            </div>
            <div className="table-summary">
              <span className="summary-chip">
                {t("全部", "Total")} <strong>{keys.length}</strong>
              </span>
              <span className="summary-chip success-chip">
                {t("启用", "Enabled")}{" "}
                <strong>{keys.filter((k) => k.enabled).length}</strong>
              </span>
              <span className="summary-chip">
                {t("停用", "Disabled")}{" "}
                <strong>{keys.filter((k) => !k.enabled).length}</strong>
              </span>
            </div>
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>{t("名称", "Name")}</th>
                    <th>{t("状态", "Status")}</th>
                    <th>{t("权限", "Scope")}</th>
                    <th>{t("频率 / 分钟", "Requests / min")}</th>
                    <th>{t("并发", "Concurrency")}</th>
                    <th>{t("创建时间", "Created")}</th>
                    <th>{t("操作", "Actions")}</th>
                  </tr>
                </thead>
                <tbody>
                  {shown.map((key) => (
                    <tr key={key.id}>
                      <td>
                        <div className="key-name">
                          <span className="key-symbol">
                            <KeyRound size={14} />
                          </span>
                          <div>
                            <strong>{key.name}</strong>
                            <small>ID {key.id?.slice(0, 10)}</small>
                          </div>
                        </div>
                      </td>
                      <td>
                        <span
                          className={
                            "status-label " + (key.enabled ? "ok" : "off")
                          }
                        >
                          <span className="status-dot" />
                          {key.enabled
                            ? t("启用", "Enabled")
                            : t("停用", "Disabled")}
                        </span>
                      </td>
                      <td>
                        <span className="pill">
                          {key.scope === "all" ? "All" : key.scope}
                        </span>
                      </td>
                      <td>
                        {key.requests_per_minute || t("不限", "Unlimited")}
                      </td>
                      <td>{key.max_concurrency || t("不限", "Unlimited")}</td>
                      <td className="nowrap">
                        <strong>
                          {new Date(
                            (key.created_at || 0) * 1000,
                          ).toLocaleDateString()}
                        </strong>
                        <small>
                          {new Date(
                            (key.created_at || 0) * 1000,
                          ).toLocaleTimeString()}
                        </small>
                      </td>
                      <td>
                        <div className="row">
                          <Button
                            variant="tertiary"
                            isIconOnly
                            aria-label={t("编辑", "Edit")}
                            onPress={() => setDraft({ ...key })}
                          >
                            <Pencil size={15} />
                          </Button>
                          <Button
                            variant="tertiary"
                            isIconOnly
                            aria-label={t("撤销", "Revoke")}
                            isDisabled={busy}
                            onPress={() => setRevoke(key)}
                          >
                            <Trash2 size={15} />
                          </Button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {!shown.length && (
                <div className="data-empty">
                  {policy
                    ? t(
                        query || scope !== "all" || status !== "all"
                          ? "没有匹配的密钥"
                          : "暂无密钥，点击「添加密钥」创建",
                        "Create your first API key",
                      )
                    : t("正在加载", "Loading")}
                </div>
              )}
            </div>
            <DataPager
              page={pageNumber}
              pageSize={pageSize}
              total={filtered.length}
              onPage={setPageNumber}
              onSize={setPageSize}
              busy={busy}
            />
          </section>
        </div>
        {policyOpen && (
          <KeyDialog close={() => setPolicyOpen(false)}>
            <div className="section-heading">
              <h2>{t("访问设置", "Access settings")}</h2>
              <Button
                variant="tertiary"
                isIconOnly
                aria-label={t("关闭", "Close")}
                onPress={() => setPolicyOpen(false)}
              >
                <X size={16} />
              </Button>
            </div>{" "}
            <div className="policy-form">
              <div>
                <Toggle
                  label={t("对外 API", "External API")}
                  value={policyDraft?.enabled ?? false}
                  onChange={(v) =>
                    policyDraft &&
                    setPolicyDraft({ ...policyDraft, enabled: v })
                  }
                />
                <p className="field-hint">
                  {t(
                    "默认关闭：仅本机免密钥、无调用限额。开启后所有解析 API 需携带密钥；远程连接还需在网络设置中开放。",
                    "Off by default: unlimited local requests without keys. When enabled, parsing APIs require a key; remote connections also require network access.",
                  )}
                </p>
              </div>
              <div className="policy-limit">
                <Field
                  label={t("API 总并发", "Total API concurrency")}
                  type="number"
                  min={0}
                  max={256}
                  value={policyDraft?.max_concurrency ?? 16}
                  onChange={(v) =>
                    policyDraft &&
                    setPolicyDraft({
                      ...policyDraft,
                      max_concurrency: Number(v),
                    })
                  }
                />
                <p className="field-hint">
                  {t(
                    "所有密钥共享；0 为不限。超出返回 429，不排队。",
                    "Shared by all keys. 0 means unlimited; excess requests return 429.",
                  )}
                </p>
              </div>
              <Button
                variant="secondary"
                isDisabled={
                  !policyDraft ||
                  busy ||
                  !Number.isInteger(policyDraft.max_concurrency) ||
                  policyDraft.max_concurrency < 0 ||
                  policyDraft.max_concurrency > 256
                }
                onPress={async () => {
                  setBusy(true);
                  try {
                    const result = await api("/api-policy", policyDraft, "PUT");
                    setPolicy(result);
                    setPolicyOpen(false);
                    message(t("已生效", "Applied"));
                  } catch (e) {
                    setError((e as Error).message);
                  } finally {
                    setBusy(false);
                  }
                }}
              >
                <Save size={15} />
                {t("保存", "Save")}
              </Button>
            </div>
          </KeyDialog>
        )}
        {draft && (
          <KeyDialog close={() => setDraft(null)}>
            <div className="section-heading">
              <h2>
                {draft.id
                  ? t("编辑 API", "Edit API")
                  : t("创建 API", "Create API")}
              </h2>
              <Button
                variant="tertiary"
                isIconOnly
                aria-label={t("关闭", "Close")}
                onPress={() => setDraft(null)}
              >
                <X size={16} />
              </Button>
            </div>
            <div className="form-stack">
              <Field
                label={t("名称", "Name")}
                value={draft.name}
                onChange={(v) => change("name", v)}
              />
              <Choice
                label={t("可调用平台", "Allowed platform")}
                value={draft.scope}
                onChange={(v) => change("scope", v)}
                options={[
                  ["all", "All"],
                  ["douyin", "Douyin"],
                  ["bilibili", "Bilibili"],
                  ["github", "GitHub"],
                ]}
              />
              <div className="form-grid">
                <Field
                  label={t("每分钟请求数", "Requests per minute")}
                  type="number"
                  min={0}
                  max={100000}
                  value={draft.requests_per_minute}
                  onChange={(v) => change("requests_per_minute", Number(v))}
                />
                <Field
                  label={t("最大并发", "Concurrency")}
                  type="number"
                  min={0}
                  max={256}
                  value={draft.max_concurrency}
                  onChange={(v) => change("max_concurrency", Number(v))}
                />
              </div>
              <p className="field-hint">
                {t(
                  "0 表示不限；单个密钥仍受 API 总并发约束。修改即时生效。",
                  "0 means unlimited. Total API concurrency still applies. Changes take effect immediately.",
                )}
              </p>
              <Toggle
                label={t("启用密钥", "Enable key")}
                value={draft.enabled}
                onChange={(v) => change("enabled", v)}
              />
            </div>
            <Button
              isDisabled={
                busy ||
                !draft.name.trim() ||
                draft.name.length > 80 ||
                !Number.isInteger(draft.requests_per_minute) ||
                draft.requests_per_minute < 0 ||
                draft.requests_per_minute > 100000 ||
                !Number.isInteger(draft.max_concurrency) ||
                draft.max_concurrency < 0 ||
                draft.max_concurrency > 256
              }
              onPress={saveKey}
            >
              <Save size={15} />
              {t("保存", "Save")}
            </Button>
          </KeyDialog>
        )}
      </div>
    </div>
  );
}

function KeyDialog({
  children,
  close,
}: {
  children: React.ReactNode;
  close: () => void;
}) {
  return (
    <Modal.Backdrop
      isOpen
      isDismissable={false}
      onOpenChange={(open) => {
        if (!open) close();
      }}
    >
      <Modal.Container placement="center">
        <Modal.Dialog
          className="panel key-editor api-key-dialog"
          aria-label="API"
        >
          {children}
        </Modal.Dialog>
      </Modal.Container>
    </Modal.Backdrop>
  );
}
