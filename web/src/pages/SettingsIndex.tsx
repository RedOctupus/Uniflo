import { useEffect, useState } from "react";
import { NavLink } from "react-router-dom";
import { useAppState } from "@/context/AppState";
import { Toggle } from "@/components/Toggle";
import { UniFloIconArrowRight } from "@/components/UniFloIcons";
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
      <section className="rounded-2xl border border-brand/40 bg-cream p-5 dark:border-goldNight-muted/50 dark:bg-night-elevated">
        <h2 className="text-lg font-semibold text-brand dark:text-goldNight-bright">外观</h2>
        <button
          type="button"
          className="mt-3 flex w-full items-center justify-between rounded-xl border border-brand/25 bg-surfaceSoft px-4 py-3 text-left text-brand hover:border-brand/50 hover:bg-surfaceCard dark:border-goldNight-muted/40 dark:bg-night-soft dark:text-goldNight-bright dark:hover:bg-night-highlight dark:hover:border-goldNight-muted/60"
          onClick={() => {
            const order: Array<"system" | "light" | "dark"> = ["system", "light", "dark"];
            const i = order.indexOf(
              theme === "system" || theme === "light" || theme === "dark" ? theme : "system",
            );
            setTheme(order[(i + 1) % order.length]);
            toast("已切换主题模式", "ok");
          }}
        >
          <span className="font-medium dark:text-goldNight-bright">深色模式</span>
          <span className="inline-flex items-center gap-1 text-sm text-ink-muted dark:text-goldNight-muted/90">
            {theme === "system" ? "跟随系统" : theme === "dark" ? "始终开启" : "始终关闭"}
            <UniFloIconArrowRight className="h-3.5 w-3.5 shrink-0 opacity-70" aria-hidden />
          </span>
        </button>
        <button
          type="button"
          className="mt-2 flex w-full items-center justify-between rounded-xl border border-brand/25 bg-surfaceSoft px-4 py-3 text-left text-brand hover:border-brand/50 hover:bg-surfaceCard dark:border-goldNight-muted/40 dark:bg-night-soft dark:text-goldNight-bright dark:hover:bg-night-highlight dark:hover:border-goldNight-muted/60"
          onClick={() => {
            setSidebarCollapsed(!sidebarCollapsed);
            toast(sidebarCollapsed ? "侧栏已展开（宽屏）" : "侧栏已收起", "ok");
          }}
        >
          <span className="font-medium dark:text-goldNight-bright">侧栏折叠</span>
          <span className="inline-flex items-center gap-1 text-sm text-ink-muted dark:text-goldNight-muted/90">
            {sidebarCollapsed ? "已收起" : "展开中"}
            <UniFloIconArrowRight className="h-3.5 w-3.5 shrink-0 opacity-70" aria-hidden />
          </span>
        </button>
      </section>

      <section className="rounded-2xl border border-brand/40 bg-cream p-5 dark:border-goldNight-muted/50 dark:bg-night-elevated">
        <h2 className="text-lg font-semibold text-brand dark:text-goldNight-bright">后端与运行时</h2>
        <p className="mt-2 text-sm text-ink-muted dark:text-goldNight-muted/95">
          以下信息来自 <code className="text-ink dark:text-goldNight-muted">GET /health</code>，与 Agent 使用同一 API 进程。
        </p>
        {health?.status === "ok" ? (
          <div className="mt-3 space-y-2 rounded-xl border border-surface-border px-4 py-3 text-sm text-ink dark:text-goldNight-bright">
            <p>
              <span className="text-ink-muted dark:text-goldNight-muted">模型：</span>{" "}
              <span className="text-ink dark:text-goldNight-bright">{health.model ?? "—"}</span>
            </p>
            <p className="break-all">
              <span className="text-ink-muted dark:text-goldNight-muted">工作台：</span>{" "}
              <span className="text-ink dark:text-goldNight-bright">{health.workspace ?? "—"}</span>
            </p>
          </div>
        ) : (
          <p className="mt-3 rounded-xl border border-warn/40 bg-warn/10 px-4 py-3 text-sm text-ink dark:text-goldNight-bright">
            未连接 API。请运行 <code className="rounded bg-surface-card px-1 dark:bg-night-soft dark:text-goldNight-muted">uniflo serve</code>{" "}
            （默认端口 8900），并确保本页通过 Vite 代理访问后端。
          </p>
        )}
      </section>

      <section className="rounded-2xl border border-brand/40 bg-cream p-5 dark:border-goldNight-muted/50 dark:bg-night-elevated">
        <h2 className="text-lg font-semibold text-brand dark:text-goldNight-bright">界面语言</h2>
        <div className="mt-2 flex items-center justify-between gap-4 rounded-xl border border-brand/25 bg-surfaceSoft px-4 py-3 dark:border-goldNight-muted/40 dark:bg-night-soft">
          <div className="min-w-0 flex-1">
            <p className="font-medium text-ink dark:text-goldNight-bright">多语言</p>
            <p className="text-xs text-ink-muted dark:text-goldNight-muted/95">
              多语言切换将在 i18n 就绪后启用
            </p>
          </div>
          <span className="shrink-0 rounded-full border border-brand/40 px-2.5 py-0.5 text-xs text-brand dark:text-goldNight-bright dark:border-goldNight-muted/50">
            即将推出
          </span>
        </div>
      </section>

      <section className="rounded-2xl border border-brand/40 bg-cream p-5 dark:border-goldNight-muted/50 dark:bg-night-elevated">
        <h2 className="text-lg font-semibold text-brand dark:text-goldNight-bright">AI 选项</h2>
        <div className="mt-2 flex items-center justify-between gap-4 rounded-xl border border-brand/25 bg-surfaceSoft px-4 py-3 dark:border-goldNight-muted/40 dark:bg-night-soft">
          <div className="min-w-0 flex-1">
            <p className="font-medium text-ink dark:text-goldNight-bright">主动建议</p>
            <p className="text-xs text-ink-muted dark:text-goldNight-muted/95">AI 建议快捷短语</p>
          </div>
          <div className="flex shrink-0 items-center">
            <Toggle
              checked={proactiveSuggestions}
              onChange={setProactiveSuggestions}
              ariaLabel="主动建议"
            />
          </div>
        </div>
        <div className="mt-2 flex items-center justify-between gap-4 rounded-xl border border-brand/25 bg-surfaceSoft px-4 py-3 dark:border-goldNight-muted/40 dark:bg-night-soft">
          <div className="min-w-0 flex-1">
            <p className="font-medium text-ink dark:text-goldNight-bright">语音输入</p>
            <p className="text-xs text-ink-muted dark:text-goldNight-muted/95">浏览器麦克风</p>
          </div>
          <div className="flex shrink-0 items-center">
            <Toggle checked={voiceInput} onChange={setVoiceInput} ariaLabel="语音输入" />
          </div>
        </div>
        <div className="mt-2 flex items-center justify-between gap-4 rounded-xl border border-brand/25 bg-surfaceSoft px-4 py-3 dark:border-goldNight-muted/40 dark:bg-night-soft">
          <div className="min-w-0 flex-1">
            <p className="font-medium text-ink dark:text-goldNight-bright">任务工作台模式</p>
            <p className="text-xs text-ink-muted dark:text-goldNight-muted/95">
              开启后，对话在满足阈值时可自动创建或复用任务工作台；关闭时需在工作台手动关联
            </p>
          </div>
          <div className="flex shrink-0 items-center">
            <Toggle checked={taskWorkspaceMode} onChange={setTaskWorkspaceMode} ariaLabel="任务工作台模式" />
          </div>
        </div>
      </section>

      <section className="rounded-2xl border border-brand/40 bg-cream p-5 dark:border-goldNight-muted/50 dark:bg-night-elevated">
        <NavLink
          to="/logo-preview"
          className="-m-5 block rounded-2xl p-5 text-lg font-semibold text-brand transition hover:bg-brand/5 dark:text-goldNight-bright dark:hover:bg-goldNight-muted/10"
        >
          品牌故事
        </NavLink>
      </section>

      <section className="rounded-2xl border border-brand/40 bg-cream p-5 dark:border-goldNight-muted/50 dark:bg-night-elevated">
        <h2 className="text-lg font-semibold text-brand dark:text-goldNight-bright">通知</h2>
        <div className="mt-3 flex items-center justify-between gap-4 rounded-xl border border-brand/25 bg-surfaceSoft px-4 py-3 dark:border-goldNight-muted/40 dark:bg-night-soft">
          <div className="min-w-0 flex-1">
            <span className="font-medium leading-snug text-ink dark:text-goldNight-bright">桌面通知</span>
            <p className="text-xs text-ink-muted dark:text-goldNight-muted/95">由浏览器控制；与后端推送无关。</p>
          </div>
          <div className="flex shrink-0 items-center">
            <Toggle checked={desktopAlerts} onChange={setDesktopAlerts} ariaLabel="桌面通知" />
          </div>
        </div>
        <div className="mt-2 flex items-center justify-between gap-4 rounded-xl border border-brand/25 bg-surfaceSoft px-4 py-3 dark:border-goldNight-muted/40 dark:bg-night-soft">
          <div className="min-w-0 flex-1">
            <span className="font-medium leading-snug text-ink dark:text-goldNight-bright">任务台账变更</span>
            <p className="text-xs text-ink-muted dark:text-goldNight-muted/95">
              轮询当前关联任务（约 5s），台账变化时用弹框提示。
            </p>
          </div>
          <div className="flex shrink-0 items-center">
            <Toggle
              checked={workspaceLedgerAlerts}
              onChange={setWorkspaceLedgerAlerts}
              ariaLabel="任务台账变更弹框"
            />
          </div>
        </div>
        <p className="mt-4 text-center text-xs text-ink-muted dark:text-goldNight-muted/90">
          Uniflo Web · 本地前端
        </p>
      </section>
    </div>
  );
}
