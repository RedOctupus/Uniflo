import { useEffect } from "react";
import { useAppState } from "@/context/AppState";
import { fetchHealth } from "@/lib/api";

export function TopBar({ onNotify }: { onNotify: (msg: string, tone?: "ok" | "err" | "info") => void }) {
  const {
    theme,
    setTheme,
    sidebarCollapsed,
    setSidebarCollapsed,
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
        <div
          className="flex h-9 w-9 items-center justify-center rounded-full bg-brand/15 text-sm font-semibold text-brand"
          title="用户"
        >
          U
        </div>
      </div>
    </header>
  );
}
