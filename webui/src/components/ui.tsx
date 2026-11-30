import {
  Button,
  Modal,
  ComboBox,
  Input,
  Label,
  TextField,
  Select,
  ListBox,
  Switch,
} from "@heroui/react";
import { useEffect, useState, type ReactNode } from "react";
import {
  Check,
  ChevronDown,
  Copy,
  Download,
  Image as ImageIcon,
  LoaderCircle,
} from "lucide-react";
import { useApp } from "../app/context";
import { download, render, type CardDocument } from "../lib/api";
export { Button };
export function Field({
  label,
  value,
  onChange,
  type = "text",
  placeholder,
  disabled = false,
  min,
  max,
  step,
}: {
  label: string;
  value: string | number;
  onChange: (v: string) => void;
  type?: any;
  placeholder?: string;
  disabled?: boolean;
  min?: number;
  max?: number;
  step?: number;
}) {
  return (
    <TextField
      className="field"
      value={String(value ?? "")}
      onChange={onChange}
      isDisabled={disabled}
      type={type}
    >
      <Label>{label}</Label>
      <Input placeholder={placeholder} min={min} max={max} step={step} />
    </TextField>
  );
}
export function Choice({
  label,
  value,
  onChange,
  options,
  disabled = false,
  searchable = false,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  options: ([string, string] | [string, string, boolean])[];
  disabled?: boolean;
  searchable?: boolean;
}) {
  if (searchable)
    return (
      <SearchChoice
        label={label}
        value={value}
        onChange={onChange}
        options={options}
        disabled={disabled}
      />
    );
  return (
    <Select
      className="field"
      aria-label={label}
      value={value}
      onChange={(v) => onChange(String(v))}
      isDisabled={disabled}
    >
      <Label>{label}</Label>
      <Select.Trigger>
        <Select.Value />
        <Select.Indicator />
      </Select.Trigger>
      <Select.Popover className="choice-popover">
        <ListBox aria-label={label} className="choices-list">
          {options.map(([key, text, off]) => (
            <ListBox.Item
              className="choice-item"
              key={key}
              id={key}
              textValue={text}
              isDisabled={off}
            >
              {text}
              <ListBox.ItemIndicator />
            </ListBox.Item>
          ))}
        </ListBox>
      </Select.Popover>
    </Select>
  );
}
export function Toggle({
  label,
  value,
  onChange,
  disabled = false,
}: {
  label: string;
  value: boolean;
  onChange: (v: boolean) => void;
  disabled?: boolean;
}) {
  return (
    <Switch
      className="toggle"
      isSelected={value}
      onChange={onChange}
      isDisabled={disabled}
    >
      <Switch.Content>
        <Label>{label}</Label>
      </Switch.Content>
      <Switch.Control>
        <Switch.Thumb />
      </Switch.Control>
    </Switch>
  );
}
export function ErrorBox({ error }: { error: string }) {
  const { message } = useApp();
  useEffect(() => {
    if (error) message(error, "error");
  }, [error, message]);
  return null;
}

export function Empty({ children }: { children: ReactNode }) {
  return (
    <div className="empty">
      <div className="empty-symbol">
        <ImageIcon size={28} />
      </div>
      <p>{children}</p>
    </div>
  );
}
export function CopyButton({
  value,
  label,
}: {
  value: string;
  label?: string;
}) {
  const { t, message } = useApp();
  const [copied, setCopied] = useState(false);
  return (
    <Button
      variant="tertiary"
      size="sm"
      onPress={async () => {
        try {
          await navigator.clipboard.writeText(value);
          setCopied(true);
          message(t("已复制", "Copied"));
          setTimeout(() => setCopied(false), 1500);
        } catch {
          message(
            t(
              "复制失败，请手动选择文本",
              "Copy failed; select the text manually",
            ),
            "error",
          );
        }
      }}
    >
      {copied ? <Check size={15} /> : <Copy size={15} />}{" "}
      {label || t("复制", "Copy")}
    </Button>
  );
}
export function Code({ value }: { value: unknown }) {
  const text =
    typeof value === "string" ? value : JSON.stringify(value, null, 2);
  return (
    <div className="code-wrap">
      <div className="code-actions">
        <CopyButton value={text} />
      </div>
      <pre>{text}</pre>
    </div>
  );
}
export function CardPreview({
  document: doc,
  external,
  revision = 0,
  mode = "svg",
  preset = "balanced",
}: {
  document?: CardDocument | null;
  external?: string;
  revision?: number;
  mode?: string;
  preset?: string;
}) {
  const { t } = useApp();
  const [url, setUrl] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!doc) {
      setUrl("");
      return;
    }
    const controller = new AbortController();
    let object = "";
    setBusy(true);
    setError("");
    const timer = setTimeout(() => {
      render(doc, mode, preset, controller.signal)
        .then((blob) => {
          if (!controller.signal.aborted) {
            object = URL.createObjectURL(blob);
            setUrl(object);
          }
        })
        .catch((e) => {
          if (!controller.signal.aborted) setError(e.message);
        })
        .finally(() => {
          if (!controller.signal.aborted) setBusy(false);
        });
    }, 350);
    return () => {
      clearTimeout(timer);
      controller.abort();
      if (object) URL.revokeObjectURL(object);
    };
  }, [doc, revision, mode, preset]);
  return (
    <div className="preview-board parallax-card" aria-busy={busy}>
      {busy && (
        <span className="preview-status">
          <LoaderCircle size={14} className="spin" />
          {t("渲染中", "Rendering")}
        </span>
      )}
      {external || url ? (
        <img
          src={external || url}
          alt={t("分享卡片预览", "Share card preview")}
          onError={() => setError(t("卡片加载失败", "Unable to load card"))}
        />
      ) : (
        <Empty>{t("卡片会显示在这里", "Your card appears here")}</Empty>
      )}
      <ErrorBox error={error} />
    </div>
  );
}
export function ExportButtons({
  document: doc,
  preset = "balanced",
  external,
}: {
  document: CardDocument | null;
  preset?: string;
  external?: string;
}) {
  const { t, message } = useApp();
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  async function save(mode: string) {
    setBusy(mode);
    setError("");
    try {
      const blob = external
        ? await (await fetch(external)).blob()
        : await render(doc!, mode, preset);
      download(blob, `cortex-card.${external ? "png" : mode}`);
      message(t("已开始下载", "Download started"));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  }
  return (
    <div>
      <div className="row">
        {!external && (
          <Button
            variant="secondary"
            isDisabled={!doc || !!busy}
            onPress={() => save("svg")}
          >
            {busy === "svg" ? (
              <LoaderCircle size={16} className="spin" />
            ) : (
              <Download size={16} />
            )}{" "}
            SVG
          </Button>
        )}
        <Button
          variant="primary"
          isDisabled={(!doc && !external) || !!busy}
          onPress={() => save("png")}
        >
          {busy === "png" ? (
            <LoaderCircle size={16} className="spin" />
          ) : (
            <Download size={16} />
          )}{" "}
          PNG
        </Button>
      </div>
      <ErrorBox error={error} />
    </div>
  );
}

export function Range({
  label,
  value,
  min,
  max,
  step = 1,
  unit = "",
  onChange,
}: {
  label: string;
  value: number;
  min: number;
  max: number;
  step?: number;
  unit?: string;
  onChange: (v: number) => void;
}) {
  return (
    <label className="range-field">
      <span>
        {label}
        <output>
          {step < 1 ? Math.round(value * 100) / 100 : value}
          {unit}
        </output>
      </span>
      <input
        type="range"
        aria-label={label}
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
      />
    </label>
  );
}

function SearchChoice({
  label,
  value,
  onChange,
  options,
  disabled,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: ([string, string] | [string, string, boolean])[];
  disabled: boolean;
}) {
  const { t } = useApp();
  return (
    <ComboBox
      className="field"
      aria-label={label}
      selectedKey={value}
      onSelectionChange={(key) => {
        if (key !== null) onChange(String(key));
      }}
      defaultItems={options.map(([id, name]) => ({ id, name }))}
      isDisabled={disabled}
      menuTrigger="focus"
    >
      <Label>{label}</Label>
      <ComboBox.InputGroup>
        <Input placeholder={t("搜索字体", "Search fonts")} />
        <ComboBox.Trigger aria-label={t("显示字体", "Show fonts")}>
          <ChevronDown size={16} />
        </ComboBox.Trigger>
      </ComboBox.InputGroup>
      <ComboBox.Popover className="choice-popover">
        <ListBox<{ id: string; name: string }>
          aria-label={label}
          renderEmptyState={() => t("没有匹配的字体", "No matching fonts")}
        >
          {(item) => (
            <ListBox.Item id={item.id} textValue={item.name}>
              {item.name}
              <ListBox.ItemIndicator />
            </ListBox.Item>
          )}
        </ListBox>
      </ComboBox.Popover>
    </ComboBox>
  );
}

export function ConfirmDialog({ title, children, action, close, onConfirm }: {
  title: string; children: ReactNode; action: string;
  close: () => void; onConfirm: () => Promise<void>;
}) {
  const { t } = useApp();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  return <Modal.Backdrop isOpen isDismissable={!busy} onOpenChange={open => { if (!open && !busy) close(); }}>
    <Modal.Container><Modal.Dialog className="panel settings-guard" aria-label={title}>
      <h2>{title}</h2><p>{children}</p>{error && <p className="error-inline" role="alert">{error}</p>}
      <div className="dialog-actions">
        <Button variant="tertiary" isDisabled={busy} onPress={close} autoFocus>{t("取消", "Cancel")}</Button>
        <Button isDisabled={busy} onPress={async () => {
          if (busy) return;
          setBusy(true); setError("");
          try { await onConfirm(); close(); }
          catch (e) { setError((e as Error).message); }
          finally { setBusy(false); }
        }}>{busy && <LoaderCircle size={16} className="spin"/>}{action}</Button>
      </div>
    </Modal.Dialog></Modal.Container>
  </Modal.Backdrop>;
}
