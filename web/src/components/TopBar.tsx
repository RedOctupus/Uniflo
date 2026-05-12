import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { useAppState } from "@/context/AppState";
import { fetchHealth } from "@/lib/api";

export function TopBar({ onNotify }: { onNotify: (msg: string, tone?: "ok" | "err" | "info") => void }) {
  const navigate = useNavigate();
  const { user, isAuthenticated, logout } = useAuth();
  const {
    theme,
    setTheme,
    sidebarCollapsed,
    setSidebarCollapsed,
    rightSidebarCollapsed,
    setRightSidebarCollapsed,
    setApiConnected,
  } = useAppState();

  useEffect(() => {
    let alive = true;
    const ping = async () => {
      const h = await fetchHealth();
      if (!alive) return;
      setApiConnected(h?.status === "ok" ? true : false);
    };
    void ping();
    const id = window.setInterval(() => void ping(), 30_000);
    return () => {
      alive = false;
      window.clearInterval(id);
    };
  }, [setApiConnected]);

  const cycleTheme = () => {
    const order: Array<"system" | "light" | "dark"> = ["system", "light", "dark"];
    const i = order.indexOf(theme === "system" || theme === "light" || theme === "dark" ? theme : "system");
    const next = order[(i + 1) % order.length];
    setTheme(next);
    onNotify(`主题：${next === "system" ? "跟随系统" : next === "dark" ? "深色" : "浅色"}`);
  };

  return (
    <header className="flex h-14 shrink-0 items-center justify-between border-b border-surface-border bg-white/90 px-4 backdrop-blur dark:bg-ink/90">
      <div className="flex items-center gap-3">
        <button
          type="button"
          className="hidden rounded-lg border border-surface-border px-2 py-1 text-xs font-medium text-ink-muted hover:border-brand hover:text-brand md:inline"
          onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
        >
          侧栏
        </button>
        <button
          type="button"
          className="hidden rounded-lg border border-surface-border px-2 py-1 text-xs font-medium text-ink-muted hover:border-brand hover:text-brand md:inline"
          onClick={() => setRightSidebarCollapsed(!rightSidebarCollapsed)}
          title={rightSidebarCollapsed ? "展开右侧会话栏" : "收起右侧会话栏"}
        >
          会话栏
        </button>
        <div className="flex items-center gap-2">
          <span className="text-lg text-brand">◆</span>
          <span className="font-semibold text-ink dark:text-white">Uniflo</span>
        </div>
      </div>
      <div className="flex items-center gap-2">
        <button
          type="button"
          className="rounded-full p-2 text-ink-muted hover:bg-surface-card hover:text-brand"
          title="通知"
          onClick={() => onNotify("暂无新通知", "info")}
        >
          🔔
        </button>
        <button
          type="button"
          className="rounded-full p-2 text-ink-muted hover:bg-surface-card hover:text-brand"
          title="切换主题"
          onClick={cycleTheme}
        >
          🌓
        </button>
        {isAuthenticated ? (
          <button
            type="button"
            className="inline-flex max-w-[5.5rem] shrink-0 items-center justify-center rounded-lg border border-surface-border px-2 py-1.5 text-[11px] font-medium leading-tight text-ink-muted hover:border-warn/50 hover:text-warn sm:max-w-none sm:px-2.5 sm:text-xs"
            title="退出 DBMS 登录"
            onClick={() => {
              void (async () => {
                try {
                  await logout();
                  onNotify("已退出登录", "ok");
                  navigate("/login");
                } catch {
                  onNotify("退出失败", "err");
                }
              })();
            }}
          >
            退出登录
          </button>
        ) : null}
        <button
          type="button"
          className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-transparent bg-brand/15 text-sm font-semibold text-brand transition hover:border-brand/40 hover:bg-brand/25"
          title={isAuthenticated ? `账号（${user?.username ?? ""}）` : "登录、注册与账号安全"}
          aria-label={isAuthenticated ? "打开账号与安全" : "打开登录与账号安全"}
          onClick={() => navigate("/settings/account")}
        >
          {(user?.username?.trim().charAt(0) || "U").toUpperCase()}
        </button>
      </div>
    </header>
  );
}
