import { Modal } from "@heroui/react";
import { lazy, Suspense, useEffect, useState, useRef } from "react";
import {
  createBrowserRouter,
  RouterProvider,
  NavLink,
  Navigate,
  Route,
  Routes,
  useLocation,
} from "react-router-dom";
import {
  BookOpen,
  KeyRound,
  ChartNoAxesCombined,
  History,
  ChevronRight,
  FlaskConical,
  Github,
  Gauge,
  Globe2,
  LoaderCircle,
  LogIn,
  LogOut,
  Monitor,
  Moon,
  Power,
  Settings2,
  SlidersHorizontal,
  Sun,
} from "lucide-react";
import { api } from "../lib/api";
import { useApp } from "./context";
import { Button, Field, ConfirmDialog } from "../components/ui";
import logoMark from "../../../main/assets/branding/cortex-mark.svg";
import logoWord from "../../../main/assets/branding/cortex-logo.svg";
import { SelectionIndicator } from "../components/SelectionIndicator";
import { usePageMotion } from "./motion";
import { Onboarding } from "../components/Onboarding";
import { BrandLoader } from "../components/BrandLoader";
import { useParallax } from "./parallax";
const Workbench = lazy(() => import("../pages/Workbench"));
const Editor = lazy(() => import("../pages/Editor"));
const Settings = lazy(() => import("../pages/Settings"));
const RendererStress = lazy(() => import("../pages/RendererStress"));
const ApiManager = lazy(() => import("../pages/ApiManager"));
const Activity = lazy(() => import("../pages/Activity"));
const Docs = lazy(() => import("../pages/Docs"));
const router = createBrowserRouter([{ path: "*", element: <Shell /> }], { basename: "/console" });
export default function App() { return <RouterProvider router={router}/>; }
function Shell() {
  const { t, lang, setLang, theme, setTheme, session, refreshSession, message } =
    useApp();
  const [login, setLogin] = useState(false);
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [stopPrompt, setStopPrompt] = useState(false);
  const [stopping, setStopping] = useState(false);
  const location = useLocation();
  const pageSurface = useRef<HTMLElement>(null);
  const navigationSurface = useRef<HTMLElement>(null);
  usePageMotion(pageSurface, ['/', '/editor', '/keys', '/activity', '/usage', '/settings', '/api', '/renderer-stress'].indexOf(location.pathname), location.pathname);
  useParallax(location.pathname);
  useEffect(() => {
    document.title =
      "Cortex · " +
      ({
        "/": t("测试台", "Workbench"),
        "/editor": t("编辑台", "Editor"),
        "/settings": t("设置", "Settings"),
        "/renderer-stress": t("渲染压力", "Render stress"),
        "/keys": t("API 管理", "API management"),
        "/activity": t("调用统计", "Analytics"),
        "/usage": t("使用记录", "Usage history"),
        "/api": t("API 文档", "API reference"),
      }[location.pathname] || "Cortex");
    window.scrollTo(0, 0);
    pageSurface.current?.scrollTo({top:0, behavior:"instant"});
  }, [location.pathname, lang]);
  const navigation = [
    ["/", t("测试台", "Workbench"), FlaskConical],
    ["/editor", t("编辑台", "Editor"), SlidersHorizontal],
    ["/keys", t("API 管理", "API management"), KeyRound],
    ["/activity", t("调用统计", "Analytics"), ChartNoAxesCombined],
    ["/usage", t("使用记录", "Usage history"), History],
    ["/settings", t("设置", "Settings"), Settings2],
    ["/renderer-stress", t("渲染压力", "Render stress"), Gauge],
    ["/api", t("API 文档", "API reference"), BookOpen],
  ] as const;
  const can = (feature: "test" | "editor" | "docs" | "admin") =>
    !!session &&
    (session.authenticated ||
      (feature !== "admin" && session.permissions[feature]));
  const locked = (
    <div className="locked panel">
      <div className="empty-symbol">
        <LogIn size={25} />
      </div>
      <h2>{t("登录后继续", "Sign in to continue")}</h2>
      <Button onPress={() => setLogin(true)}>
        {t("管理员登录", "Administrator sign-in")}
        <ChevronRight size={15} />
      </Button>
    </div>
  );
  return (
    <div className="shell">
      {stopPrompt && <ConfirmDialog title={t("停止 Cortex 服务", "Stop Cortex service")}
        action={t("停止服务", "Stop service")} close={() => setStopPrompt(false)}
        onConfirm={async () => {
          setStopPrompt(false);
          try { await api("/stop", {}); setStopping(true); }
          catch (error) { message((error as Error).message, "error"); }
        }}>
        {t("服务停止后网页将断开。之后可重新运行 start.py 启动。", "The page will disconnect when the service stops. Run start.py to start it again.")}
      </ConfirmDialog>}
      {stopping && <div className="service-stop-screen" role="status" aria-live="polite">
        <Power size={34}/><h1>{t("服务已停止", "Service stopped")}</h1>
        <p>{t("可以关闭此页面。重新运行 start.py 即可启动 Cortex。", "You can close this page. Run start.py to start Cortex again.")}</p>
      </div>}
      <a className="skip-link" href="#main">
        {t("跳到内容", "Skip to content")}
      </a>
      <aside className="sidebar">
        <NavLink to="/" className="brand">
          <img className="brand-wordmark" src={logoWord} alt="Cortex" />
          <img className="brand-mark" src={logoMark} alt="Cortex" />
        </NavLink>
        <nav ref={navigationSurface} className="motion-navigation" data-tour="navigation" aria-label={t("主导航", "Main navigation")}>
          <SelectionIndicator container={navigationSurface} active={location.pathname}/>
          {navigation.map(([path, label, Icon]) => (
            <NavLink
              key={path}
              to={path}
              end={path === "/"}
              className={({ isActive }) =>
                "nav-link " + (isActive ? "active" : "")
              }
            >
              <Icon size={19} />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <a className="sidebar-github" href="https://github.com/ransen1337-star/Cortex"
            target="_blank" rel="noreferrer" aria-label="Cortex on GitHub" title="GitHub">
            <Github size={19} /><span>GitHub</span>
          </a>
          {session?.authenticated && <Button variant="tertiary" size="sm" className="sidebar-stop"
            aria-label={t("停止服务", "Stop service")}
            onPress={() => setStopPrompt(true)}><Power size={17}/><span>{t("停止服务", "Stop service")}</span></Button>}
        </div>
      </aside>
      <div
        className={
          "workspace " +
          ("bounded-workspace " +
            (location.pathname === "/editor" ? "editor-workspace" : ""))
        }
      >
        <div className="ambient-light" aria-hidden="true" />
        <header className="topbar">
          <div className="breadcrumb">
            <span>Cortex</span>
            <ChevronRight size={13} />
            <span key={location.pathname}>
              {navigation.find(([p]) => p === location.pathname)?.[1] ||
                "Console"}
            </span>
          </div>
          <div className="row">
            <Button
              variant="tertiary"
              size="sm"
              onPress={() => setLang(lang === "zh" ? "en" : "zh")}
              aria-label={t("切换语言", "Switch language")}
            >
              <Globe2 size={16} />
              {lang === "zh" ? "EN" : "中文"}
            </Button>
            <Button
              variant="tertiary"
              isIconOnly
              size="sm"
              aria-label={t("切换主题", "Switch theme")}
              onPress={() =>
                setTheme(
                  theme === "system"
                    ? "light"
                    : theme === "light"
                      ? "dark"
                      : "system",
                )
              }
            >
              {theme === "dark" ? (
                <Moon size={17} />
              ) : theme === "light" ? (
                <Sun size={17} />
              ) : (
                <Monitor size={17} />
              )}
            </Button>
            <div className="top-divider" />
            {session?.authenticated ? (
              <>
                {session.local ? (
                  <span className="local-badge">
                    <span className="dot" />
                    {t("本机", "Local")}
                  </span>
                ) : (
                  <Button
                    variant="tertiary"
                    size="sm"
                    isDisabled={busy}
                    onPress={async () => {
                      setBusy(true);
                      try { await api("/auth/logout", {}); await refreshSession(); }
                      catch (e) { message((e as Error).message, "error"); }
                      finally { setBusy(false); }
                    }}
                  >
                    <LogOut size={15} />
                    {t("退出", "Sign out")}
                  </Button>
                )}
              </>
            ) : (
              <Button
                variant="secondary"
                size="sm"
                onPress={() => setLogin(true)}
              >
                <LogIn size={15} />
                {t("登录", "Sign in")}
              </Button>
            )}
          </div>
        </header>
        <main
          ref={pageSurface}
          id="main"
          className={
            "page-bounded " +
            (location.pathname === "/editor"
              ? "page-editor"
              : "page-" + (location.pathname.slice(1) || "workbench"))
          }
        >
          {!session ? (
            <div className="loading-state">
              <LoaderCircle className="spin" />
              {t("连接服务", "Connecting")}
            </div>
          ) : (
            <Suspense
              fallback={
                <div className="loading-state">
                  <LoaderCircle className="spin" />
                </div>
              }
            >
              <Routes>
                <Route
                  path="/"
                  element={can("test") ? <Workbench /> : locked}
                />
                <Route
                  path="/editor"
                  element={can("editor") ? <Editor /> : locked}
                />
                <Route
                  path="/settings"
                  element={can("admin") ? <Settings /> : locked}
                />
                <Route path="/renderer-stress" element={can("admin") ? <RendererStress /> : locked} />
                <Route
                  path="/keys"
                  element={can("admin") ? <ApiManager /> : locked}
                />
                <Route
                  path="/activity"
                  element={can("admin") ? <Activity /> : locked}
                />
                <Route
                  path="/usage"
                  element={can("admin") ? <Activity records /> : locked}
                />
                <Route path="/api" element={can("docs") ? <Docs /> : locked} />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </Suspense>
          )}
        </main>
        <footer className="footer">
          <span>Cortex</span>
          <a href="/LICENSE" target="_blank" rel="noreferrer">
            PolyForm Noncommercial 1.0.0
          </a>
        </footer>
      </div>
      <BrandLoader />
      <Onboarding />
      {login && (
        <LoginDialog
          close={() => {
            setLogin(false);
            setError("");
          }}
        >
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              setBusy(true);
              setError("");
              try {
                await api("/auth/login", { password });
                setPassword("");
                await refreshSession();
                setLogin(false);
              } catch (e) {
                setError((e as Error).message);
              } finally {
                setBusy(false);
              }
            }}
          >
            <h2>{t("管理员登录", "Administrator sign-in")}</h2>
            <Field
              label={t("密码", "Password")}
              type="password"
              value={password}
              onChange={setPassword}
            />
            {error && <p className="error-inline" role="alert">{error}</p>}
            <div className="dialog-actions">
              <Button variant="tertiary" onPress={() => setLogin(false)}>
                {t("取消", "Cancel")}
              </Button>
              <Button type="submit" isDisabled={!password || busy}>
                {busy && <LoaderCircle size={15} className="spin" />}
                {t("登录", "Sign in")}
              </Button>
            </div>
          </form>
        </LoginDialog>
      )}
    </div>
  );
}
function LoginDialog({
  children,
  close,
}: {
  children: React.ReactNode;
  close: () => void;
}) {
  const { t } = useApp();
  return <Modal.Backdrop isOpen isDismissable onOpenChange={open => { if (!open) close(); }}>
    <Modal.Container placement="center"><Modal.Dialog className="login-dialog" aria-label={t('管理员登录','Administrator sign-in')}>{children}</Modal.Dialog></Modal.Container>
  </Modal.Backdrop>;
}
