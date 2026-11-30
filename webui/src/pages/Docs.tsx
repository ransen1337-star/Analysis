import { usePageMotion } from "../app/motion";
import { useEffect, useRef, useState } from "react";
import {
  BookOpen,
  ChevronRight,
  LoaderCircle,
  Play,
  Square,
} from "lucide-react";
import { useApp } from "../app/context";
import { call } from "../lib/api";
import { operations, fields } from "../lib/translations";
import { Button, Field, Code, ErrorBox, CopyButton } from "../components/ui";
function schemaName(schema: any): string {
  return (
    schema?.$ref?.split("/").pop() ||
    schema?.type ||
    schema?.anyOf?.map(schemaName).join(" | ") ||
    "—"
  );
}
export default function Docs() {
  const { t } = useApp();
  const [spec, setSpec] = useState<any>(null);
  const [selected, setSelected] = useState("");
  const [values, setValues] = useState<Record<string, string>>({});
  const [key, setKey] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [response, setResponse] = useState<any>(null);
  const [image, setImage] = useState("");
  const abort = useRef<AbortController | null>(null);
  const sequence = useRef(0);
  useEffect(() => {
    call("/openapi.json")
      .then((r) => r.json())
      .then((data) => {
        setSpec(data);
        setSelected(
          Object.keys(data.paths).find((p) =>
            p.includes("bilibili/video-analysis"),
          ) || Object.keys(data.paths)[0],
        );
      })
      .catch((e) => setError(e.message));
    return () => abort.current?.abort();
  }, []);
  useEffect(() => {
    abort.current?.abort();
    sequence.current++;
    setBusy(false);
    setResponse(null);
    setError("");
    setValues({});
    setImage((old) => {
      if (old) URL.revokeObjectURL(old);
      return "";
    });
  }, [selected]);
  const content = useRef<HTMLDivElement>(null);
  usePageMotion(content, Object.keys(spec?.paths || {}).indexOf(selected), selected);
  const operation = spec?.paths?.[selected]?.get;
  const params = operation?.parameters || [];
  const query = new URLSearchParams();
  params.forEach((p: any) => {
    if (values[p.name]) query.set(p.name, values[p.name]);
  });
  const requestUrl =
    location.origin + selected + (query.size ? "?" + query : "");
  const quote = (s: string) => "'" + s.replace(/'/g, "'\\''") + "'";
  const curl =
    "curl " +
    quote(requestUrl) +
    (key ? " \\\n  -H " + quote("Authorization: Bearer " + key) : "");
  function fillExamples() {
    const next: Record<string, string> = {};
    params.forEach((p: any) => {
      const value = p.schema?.examples?.[0] ?? p.schema?.default ?? p.example;
      if (value !== undefined) next[p.name] = String(value);
    });
    setValues(next);
  }
  async function run() {
    abort.current?.abort();
    const controller = new AbortController();
    abort.current = controller;
    const seq = ++sequence.current;
    setBusy(true);
    setError("");
    const start = performance.now();
    try {
      const res = await fetch(selected + (query.size ? "?" + query : ""), {
        headers: key ? { Authorization: "Bearer " + key } : {},
        signal: controller.signal,
      });
      const type = res.headers.get("content-type") || "";
      let body;
      if (type.startsWith("image/")) {
        const blob = await res.blob();
        body = { type, size: blob.size };
        if (seq === sequence.current)
          setImage((old) => {
            if (old) URL.revokeObjectURL(old);
            return URL.createObjectURL(blob);
          });
      } else {
        body = type.includes("json") ? await res.json() : await res.text();
        if (seq === sequence.current) setImage("");
      }
      if (seq === sequence.current)
        setResponse({
          status: res.status,
          duration: Math.round(performance.now() - start),
          headers: Object.fromEntries(res.headers),
          body,
        });
    } catch (e) {
      if (!controller.signal.aborted) setError((e as Error).message);
    } finally {
      if (seq === sequence.current) setBusy(false);
    }
  }
  return (
    <>
      <div className="page-title">
        <div>
          <span className="page-icon">
            <BookOpen size={21} />
          </span>
          <h1>{t("API 文档", "API reference")}</h1>
        </div>
        <a
          className="quiet-link"
          href="/openapi.json"
          target="_blank"
          rel="noreferrer"
        >
          OpenAPI <ChevronRight size={14} />
        </a>
      </div>
      <ErrorBox error={error} />
      {spec ? (
        <div className="docs-layout">
          <aside
            className="panel endpoint-list"
            aria-label={t("接口列表", "API endpoints")}
          >
            {Object.entries(spec.paths)
              .filter(([, v]: any) => v.get)
              .map(([path, v]: any) => (
                <button
                  key={path}
                  className={selected === path ? "selected" : ""}
                  onClick={() => setSelected(path)}
                >
                  <span className="method">GET</span>
                  <span>
                    {t(
                      operations[v.get.summary] || v.get.summary || path,
                      v.get.summary || path,
                    )}
                    <small>{path.replace("/api/v1/", "")}</small>
                  </span>
                </button>
              ))}
          </aside>
          <div ref={content} className="docs-main">
            {operation && (
              <>
                <section className="panel docs-operation">
                  <div className="endpoint-heading">
                    <span className="method">GET</span>
                    <code>{selected}</code>
                  </div>
                  <h2>
                    {t(
                      operations[operation.summary] || operation.summary,
                      operation.summary,
                    )}
                  </h2>
                  <div className="section-heading">
                    <h3>{t("请求参数", "Parameters")}</h3>
                    <Button variant="tertiary" size="sm" onPress={fillExamples}>
                      {t("填入示例", "Fill example")}
                    </Button>
                  </div>
                  {params.length ? (
                    <div className="form-stack">
                      {params.map((p: any) => (
                        <Field
                          key={p.name}
                          label={
                            p.name +
                            (p.required ? " *" : "") +
                            (p.schema?.enum
                              ? " · " + p.schema.enum.join(" / ")
                              : "")
                          }
                          value={values[p.name] || ""}
                          onChange={(v) =>
                            setValues((s) => ({ ...s, [p.name]: v }))
                          }
                          placeholder={String(
                            p.schema?.examples?.[0] ?? p.schema?.default ?? "",
                          )}
                        />
                      ))}
                    </div>
                  ) : (
                    <p className="subtle">{t("无参数", "No parameters")}</p>
                  )}
                  <details className="optional-key">
                    <summary>{t("API 密钥", "API key")}</summary>
                    <p className="field-hint">
                      {t(
                        "开启对外 API 后必填；关闭时仅本机可免密钥调用。",
                        "Required when external API is enabled. When disabled, only local requests can omit a key.",
                      )}
                    </p>
                    <Field
                      label="Bearer token"
                      type="password"
                      value={key}
                      onChange={setKey}
                    />
                  </details>
                  <div className="docs-actions">
                    <div className="row">
                      <Button
                        onPress={run}
                        isDisabled={
                          busy ||
                          params.some((p: any) => p.required && !values[p.name])
                        }
                      >
                        {busy ? (
                          <LoaderCircle size={15} className="spin" />
                        ) : (
                          <Play size={15} />
                        )}{" "}
                        {t("发送请求", "Send request")}
                      </Button>
                      {busy && (
                        <Button
                          variant="tertiary"
                          onPress={() => {
                            sequence.current++;
                            abort.current?.abort();
                            setBusy(false);
                          }}
                        >
                          <Square size={14} />
                          {t("取消", "Cancel")}
                        </Button>
                      )}
                    </div>
                    <CopyButton
                      value={requestUrl}
                      label={t("复制 URL", "Copy URL")}
                    />
                  </div>
                </section>
                <section>
                  <div className="section-heading">
                    <h2>cURL</h2>
                  </div>
                  <Code value={curl} />
                </section>
                <section>
                  <div className="section-heading">
                    <h2>{t("响应", "Response")}</h2>
                    {response && (
                      <span
                        className={
                          "pill " + (response.status >= 400 ? "bad" : "")
                        }
                      >
                        <span className="dot" />
                        {response.status} · {response.duration} ms
                      </span>
                    )}
                  </div>
                  {response ? (
                    <>
                      {image && (
                        <div className="preview-board">
                          <img
                            src={image}
                            alt={t("接口图片响应", "API image response")}
                          />
                        </div>
                      )}
                      <Code value={response.body} />
                      <details className="response-headers">
                        <summary>{t("响应头", "Response headers")}</summary>
                        <Code value={response.headers} />
                      </details>
                    </>
                  ) : (
                    <div className="panel response-empty">
                      {t(
                        "发送请求后显示响应",
                        "Send a request to see its response",
                      )}
                    </div>
                  )}
                </section>
                <section className="panel docs-operation">
                  <h2>{t("返回结构", "Response schema")}</h2>
                  {Object.entries(operation.responses || {}).map(
                    ([status, value]: any) => (
                      <div className="schema-response" key={status}>
                        <div className="section-heading">
                          <h3>{status}</h3>
                          <span className="subtle">
                            {t(
                              operations[value.description] ||
                                value.description,
                              value.description,
                            )}
                          </span>
                        </div>
                        {Object.entries(value.content || {}).map(
                          ([media, content]: any) => (
                            <div key={media}>
                              <code className="subtle">{media}</code>
                              <Schema
                                schema={content.schema}
                                spec={spec}
                                depth={0}
                              />
                              {content.examples && (
                                <details>
                                  <summary>
                                    {t("响应示例", "Response examples")}
                                  </summary>
                                  <Code
                                    value={Object.fromEntries(
                                      Object.entries(content.examples).map(
                                        ([k, v]: any) => [k, v.value],
                                      ),
                                    )}
                                  />
                                </details>
                              )}
                            </div>
                          ),
                        )}
                      </div>
                    ),
                  )}
                </section>
              </>
            )}
          </div>
        </div>
      ) : (
        !error && (
          <div className="loading-state">
            <LoaderCircle className="spin" />
            {t("读取接口", "Loading API reference")}
          </div>
        )
      )}
    </>
  );
}
function Schema({
  schema,
  spec,
  depth,
}: {
  schema: any;
  spec: any;
  depth: number;
}) {
  const { t } = useApp();
  if (!schema || depth > 4) return null;
  const resolved = schema.$ref
    ? spec.components?.schemas?.[schema.$ref.split("/").pop()]
    : schema;
  if (!resolved) return <code>{schemaName(schema)}</code>;
  if (resolved.anyOf)
    return (
      <>
        {resolved.anyOf.map((s: any, i: number) => (
          <Schema key={i} schema={s} spec={spec} depth={depth + 1} />
        ))}
      </>
    );
  if (resolved.type === "array")
    return (
      <div className="schema-array">
        Array&lt;{schemaName(resolved.items)}&gt;
        <Schema schema={resolved.items} spec={spec} depth={depth + 1} />
      </div>
    );
  if (!resolved.properties) return <code>{resolved.type || "binary"}</code>;
  return (
    <div className="schema-fields">
      {Object.entries(resolved.properties).map(([key, value]: any) => (
        <div key={key} className="schema-field">
          <div>
            <code>
              {key}
              {resolved.required?.includes(key) ? " *" : ""}
            </code>
            <span className="subtle">{schemaName(value)}</span>
          </div>
          {value.$ref || value.type === "array" || value.anyOf ? (
            <details>
              <summary>
                {t(
                  fields[key] || value.description || key,
                  value.description || key,
                )}
              </summary>
              <Schema schema={value} spec={spec} depth={depth + 1} />
            </details>
          ) : (
            <p>
              {t(
                fields[key] || value.description || value.title,
                value.description || value.title,
              )}
            </p>
          )}
        </div>
      ))}
    </div>
  );
}
