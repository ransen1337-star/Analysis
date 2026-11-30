import {
  createContext,
  useContext,
  useEffect,
  useState,
  useCallback,
  type ReactNode,
} from "react";
import { Button, Modal } from "@heroui/react";
import { CircleCheck, CircleAlert, TriangleAlert, X } from "lucide-react";
import { api, localizeError, setCsrf, setErrorLanguage, blankDocument, type CardDocument } from "../lib/api";
import { stored, persist, preferenceDefaults, type Preferences } from "./preferences";
type Session = {
  authenticated: boolean;
  csrf: string;
  local: boolean;
  defaults?: { mode: string; preset: string; theme: string; language: string } & Preferences;
  permissions: { test: boolean; editor: boolean; docs: boolean };
};
type Context = {
  preferences: Preferences;
  setPreferences: (v: Partial<Preferences>) => void;
  lang: string;
  setLang: (v: string) => void;
  theme: string;
  setTheme: (v: string) => void;
  t: (zh: string, en: string) => string;
  session: Session | null;
  refreshSession: () => Promise<void>;
  doc: CardDocument;
  setDoc: (v: CardDocument) => void;
  message: (v: string, tone?: "success" | "error" | "warning") => void;
};
const Ctx = createContext<Context>(null!);
export const useApp = () => useContext(Ctx);
export function Provider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState(
    () => localStorage.getItem("cortex.lang") || "zh",
  );
  const [theme, setTheme] = useState(
    () => localStorage.getItem("cortex.theme") || "system",
  );
  const [preferences, setPreferencesState] = useState<Preferences>(() => stored("cortex.preferences", preferenceDefaults));
  const setPreferences = useCallback((value: Partial<Preferences>) => {
    setPreferencesState(previous => {
      const next = { ...previous, ...value };
      persist("cortex.preferences", next);
      return next;
    });
  }, []);
  const [session, setSession] = useState<Session | null>(null);
  const [notice, setNotice] = useState<{
    text: string;
    tone: "success" | "error" | "warning";
    id: number;
  } | null>(null);
  const [noticeClosing, setNoticeClosing] = useState(false);
  const [errorDialog, setErrorDialog] = useState("");
  useEffect(() => setErrorLanguage(lang), [lang]);
  const message = useCallback(
    (text: string, tone: "success" | "error" | "warning" = "success") => {
      if (tone === "error") {
        setErrorDialog((current) => current || localizeError(text));
        return;
      }
      setNotice({ text, tone, id: Date.now() });
    },
    [],
  );
  const [doc, setDocState] = useState<CardDocument>(() => {
    try {
      const d = JSON.parse(localStorage.getItem("cortex.draft") || "null");
      if (d?.version === 1 && d.data && d.style) {
        if (!d.platform) {
          const url = d.data.canonical_url || "";
          d.platform = url.includes("github.com")
            ? "github"
            : url.includes("douyin.com")
              ? "douyin"
              : url.includes("bilibili.com")
                ? "bilibili"
                : "custom";
        }
        return d;
      }
      return blankDocument();
    } catch {
      return blankDocument();
    }
  });
  const setDoc = useCallback((value: CardDocument) => {
    setDocState(value);
    try {
      localStorage.setItem("cortex.draft", JSON.stringify(value));
    } catch {
      /* Browser storage can be unavailable. */
    }
  }, []);
  const refreshSession = useCallback(async () => {
    const value = await api("/auth/session");
    setCsrf(value.csrf);
    setSession(value);
    if (value.defaults) {
      if (!localStorage.getItem('cortex.lang')) setLang(value.defaults.language);
      if (!localStorage.getItem('cortex.theme')) setTheme(value.defaults.theme);
      if (!localStorage.getItem('cortex.preferences')) setPreferencesState({ ...preferenceDefaults, ...Object.fromEntries(Object.keys(preferenceDefaults).map(key => [key, value.defaults[key]])) });
    }
  }, []);
  useEffect(() => {
    refreshSession().catch((e) => message(e.message, "error"));
  }, [refreshSession]);
  useEffect(() => {
    if (session) localStorage.setItem("cortex.lang", lang);
    document.documentElement.lang = lang === "zh" ? "zh-CN" : "en";
  }, [lang, session]);
  useEffect(() => {
    if (session) localStorage.setItem("cortex.theme", theme);
    const media = matchMedia("(prefers-color-scheme: dark)");
    const apply = () => {
      document.documentElement.classList.toggle(
        "dark",
        theme === "dark" || (theme === "system" && media.matches),
      );
      document.documentElement.dataset.theme =
        theme === "dark" || (theme === "system" && media.matches)
          ? "dark"
          : "light";
    };
    apply();
    media.addEventListener("change", apply);
    return () => media.removeEventListener("change", apply);
  }, [theme, session]);
  useEffect(() => {
    document.documentElement.dataset.motion = preferences.motion ? 'on' : 'off';
  }, [preferences.motion]);
  useEffect(() => {
    setNoticeClosing(false);
    if (notice) {
      const id = setTimeout(
        () => setNoticeClosing(true),
        notice.tone === "success" ? 4000 : 8000,
      );
      return () => clearTimeout(id);
    }
  }, [notice]);
  useEffect(() => {
    if (!noticeClosing) return;
    const timer = setTimeout(() => setNotice(null), 180);
    return () => clearTimeout(timer);
  }, [noticeClosing]);
  return (
    <Ctx.Provider
      value={{
        preferences,
        setPreferences,
        lang,
        setLang,
        theme,
        setTheme,
        t: (zh, en) => (lang === "zh" ? zh : en),
        session,
        refreshSession,
        doc,
        setDoc,
        message,
      }}
    >
      {children}
      {errorDialog && (
        <Modal.Backdrop isOpen onOpenChange={(open) => { if (!open) setErrorDialog(""); }}>
          <Modal.Container>
            <Modal.Dialog className="panel error-dialog" aria-label={lang === "zh" ? "操作失败" : "Something went wrong"}>
              <span className="error-dialog-icon"><CircleAlert size={22} /></span>
              <div className="error-dialog-copy">
                <h2>{lang === "zh" ? "操作失败" : "Something went wrong"}</h2>
                <p role="alert">{errorDialog}</p>
              </div>
              <Button onPress={() => setErrorDialog("")}>{lang === "zh" ? "知道了" : "Got it"}</Button>
            </Modal.Dialog>
          </Modal.Container>
        </Modal.Backdrop>
      )}
      {notice && (
        <div
          className={"notice notice-" + notice.tone + (noticeClosing ? " notice-leaving" : "")}
          key={notice.id}
          role={notice.tone === "error" ? "alert" : "status"}
        >
          <span className="notice-icon">
            {notice.tone === "success" ? (
              <CircleCheck size={23} strokeWidth={2.7} />
            ) : notice.tone === "error" ? (
              <CircleAlert size={23} strokeWidth={2.7} />
            ) : (
              <TriangleAlert size={23} strokeWidth={2.7} />
            )}
          </span>
          <span>{notice.text}</span>
          <button
            onClick={() => setNoticeClosing(true)}
            aria-label={lang === "zh" ? "关闭通知" : "Dismiss notification"}
          >
            <X size={16} strokeWidth={2.5} />
          </button>
        </div>
      )}
    </Ctx.Provider>
  );
}
