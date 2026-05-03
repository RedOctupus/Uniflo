import { useEffect, useState } from "react";
import { useAppState } from "@/context/AppState";
import { Toggle } from "@/components/Toggle";
import { fetchHealth, type HealthInfo } from "@/lib/api";
import { useSettingsOutlet } from "@/hooks/useSettingsOutlet";

/** 设置 → 常规 */
export function SettingsIndex() {
  const { toast } = useSettingsOutlet();
  const {
    theme,
    setTheme,
    proactiveSuggestions,
    setProactiveSuggestions,
    voiceInput,
    setVoiceInput,
    desktopAlerts,
    setDesktopAlerts,
    sidebarCollapsed,
    setSidebarCollapsed,
    taskWorkspaceMode,
    setTaskWorkspaceMode,
    workspaceLedgerAlerts,
    setWorkspaceLedgerAlerts,
  } = useAppState();

  const [health, setHealth] = useState<HealthInfo | null>(null);

  useEffect(() => {
    let alive = true;
    (async () => {
      const h = await fetchHealth();
      if (alive) setHealth(h);
    })();
    return () => {
      alive = false;
    };
  }, []);

  return (
    <div className="space-y-8">
      <section className="rounded-2xl border border-surface-border bg-white p-5 panel-night">
        <h2 className="text-lg font-semibold text-ink dark:text-white">外观</h2>
        <button
          type="button"
          className="mt-3 flex w-full items-center justify-between rounded-xl border border-surface-border px-4 py-3 text-left hover:border-brand/40"
          onClick={() => {
            const order: Array<"system" | "light" | "dark"> = ["system", "light", "dark"];
            const i = order.indexOf(
              theme === "system" || theme === "light" || theme === "dark" ? theme : "system",
            );
            setTheme(order[(i + 1) % order.length]);
            toast("已切换主题模式", "ok");
          }}
        >
          <span className="font-medium text-ink dark:text-white">深色模式</span>
          <span className="text-sm text-ink-muted">
            {theme === "system" ? "跟随系统" : theme === "dark" ? "始终开启" : "始终关闭"} →
          </span>
        </button>
        <button
          type="button"
          className="mt-2 flex w-full items-center justify-between rounded-xl border border-surface-border px-4 py-3 text-left hover:border-brand/40"
          onClick={() => {
            setSidebarCollapsed(!sidebarCollapsed);
            toast(sidebarCollapsed ? "侧栏已展开（宽屏）" : "侧栏已收起", "ok");
          }}
        >
          <span className="font-medium text-ink dark:text-white">侧栏折叠</span>
          <span className="text-sm text-ink-muted">{sidebarCollapsed ? "已收起 →" : "展开中 →"}</span>
        </button>
      </section>

      <section className="rounded-2xl border border-surface-border bg-white p-5 panel-night">
        <h2 className="text-lg font-semibold text-ink dark:text-white">后端与工作区</h2>
        <p className="mt-2 text-sm text-ink-muted">
          以下信息来自 <code className="text-ink">GET /health</code>，与 Agent 使用同一 API 进程。
        </p>
        {health?.status === "ok" ? (
          <div className="mt-3 space-y-2 rounded-xl border border-surface-border px-4 py-3 text-sm">
            <p className="text-ink dark:text-onDark">
              <span className="text-ink-muted">模型：</span> {health.model ?? "—"}
            </p>
            <p className="break-all text-ink dark:text-onDark">
              <span className="text-ink-muted">工作区：</span> {health.workspace ?? "—"}
            </p>
          </div>
        ) : (
          <p className="mt-3 rounded-xl border border-warn/40 bg-warn/10 px-4 py-3 text-sm text-ink">
            未连接 API。请运行 <code className="rounded bg-surface-card px-1">uniflo serve</code>{" "}
            （默认端口 8900），并确保本页通过 Vite 代理访问后端。
          </p>
        )}
      </section>

      <section className="rounded-2xl border border-surface-border bg-white p-5 panel-night">
        <h2 className="text-lg font-semibold text-ink dark:text-white">AI 选项</h2>
        <div className="mt-2 flex items-center justify-between gap-4 rounded-xl border border-surface-border px-4 py-3">
          <div className="min-w-0 flex-1">
            <p className="font-medium text-ink dark:text-white">主动建议</p>
            <p className="text-xs text-ink-muted">AI 建议快捷短语</p>
          </div>
          <div className="flex shrink-0 items-center">
            <Toggle
              checked={proactiveSuggestions}
              onChange={setProactiveSuggestions}
              ariaLabel="主动建议"
            />
          </div>
        </div>
        <div className="mt-2 flex items-center justify-between gap-4 rounded-xl border border-surface-border px-4 py-3">
          <div className="min-w-0 flex-1">
            <p className="font-medium text-ink dark:text-white">语音输入</p>
            <p className="text-xs text-ink-muted">浏览器麦克风</p>
          </div>
          <div className="flex shrink-0 items-center">
            <Toggle checked={voiceInput} onChange={setVoiceInput} ariaLabel="语音输入" />
          </div>
        </div>
        <div className="mt-2 flex items-center justify-between gap-4 rounded-xl border border-surface-border px-4 py-3">
          <div className="min-w-0 flex-1">
            <p className="font-medium text-ink dark:text-white">任务工作区模式</p>
            <p className="text-xs text-ink-muted">对话每轮创建或复用独立任务工作区（与首页输入区开关同步）</p>
          </div>
          <div className="flex shrink-0 items-center">
            <Toggle checked={taskWorkspaceMode} onChange={setTaskWorkspaceMode} ariaLabel="任务工作区模式" />
          </div>
        </div>
      </section>

      <section className="rounded-2xl border border-surface-border bg-white p-5 panel-night">
        <h2 className="text-lg font-semibold text-ink dark:text-white">通知</h2>
        <div className="mt-3 flex items-center justify-between gap-4 rounded-xl border border-surface-border px-4 py-3">
          <div className="min-w-0 flex-1">
            <span className="font-medium leading-snug text-ink dark:text-white">桌面通知</span>
            <p className="text-xs text-ink-muted">由浏览器控制；与后端推送无关。</p>
          </div>
          <div className="flex shrink-0 items-center">
            <Toggle checked={desktopAlerts} onChange={setDesktopAlerts} ariaLabel="桌面通知" />
          </div>
        </div>
        <div className="mt-2 flex items-center justify-between gap-4 rounded-xl border border-surface-border px-4 py-3">
          <div className="min-w-0 flex-1">
            <span className="font-medium leading-snug text-ink dark:text-white">任务台账变更</span>
            <p className="text-xs text-ink-muted">轮询当前关联任务（约 5s），台账变化时用弹框提示。</p>
          </div>
          <div className="flex shrink-0 items-center">
            <Toggle
              checked={workspaceLedgerAlerts}
              onChange={setWorkspaceLedgerAlerts}
              ariaLabel="任务台账变更弹框"
            />
          </div>
        </div>
        <p className="mt-4 text-center text-xs text-ink-muted">Uniflo Web · 本地前端</p>
      </section>
    </div>
  );
}
