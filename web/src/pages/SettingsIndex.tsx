import { useEffect, useState } from "react";
import { useAppState } from "@/context/AppState";
import { Toggle } from "@/components/Toggle";
import { fetchHealth, type HealthInfo } from "@/lib/api";
import { useSettingsOutlet } from "@/hooks/useSettingsOutlet";

const SECTION = "typeless-panel p-5 md:p-6";
const SETTING_ROW =
  "typeless-row flex w-full items-center justify-between gap-4 px-4 py-3 text-left";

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
    rightSidebarCollapsed,
    setRightSidebarCollapsed,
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
    <div className="space-y-5">
      <section className={SECTION}>
        <p className="typeless-kicker">Appearance</p>
        <h2 className="typeless-heading mt-1 text-[28px]">外观</h2>
        <button
          type="button"
          className={`${SETTING_ROW} mt-4`}
          onClick={() => {
            const order: Array<"system" | "light" | "dark"> = ["system", "light", "dark"];
            const i = order.indexOf(
              theme === "system" || theme === "light" || theme === "dark" ? theme : "system",
            );
            setTheme(order[(i + 1) % order.length]);
            toast("已切换主题模式", "ok");
          }}
        >
          <span className="font-medium text-ink dark:text-onDark">深色模式</span>
          <span className="typeless-muted text-sm">
            {theme === "system" ? "跟随系统" : theme === "dark" ? "始终开启" : "始终关闭"} →
          </span>
        </button>
        <button
          type="button"
          className={`${SETTING_ROW} mt-2`}
          onClick={() => {
            setSidebarCollapsed(!sidebarCollapsed);
            toast(sidebarCollapsed ? "侧栏已展开（宽屏）" : "侧栏已收起", "ok");
          }}
        >
          <span className="font-medium text-ink dark:text-onDark">侧栏折叠</span>
          <span className="typeless-muted text-sm">{sidebarCollapsed ? "已收起 →" : "展开中 →"}</span>
        </button>
        <button
          type="button"
          className={`${SETTING_ROW} mt-2`}
          onClick={() => {
            setRightSidebarCollapsed(!rightSidebarCollapsed);
            toast(rightSidebarCollapsed ? "右侧会话栏已展开" : "右侧会话栏已收起", "ok");
          }}
        >
          <span className="font-medium text-ink dark:text-onDark">会话栏折叠</span>
          <span className="typeless-muted text-sm">{rightSidebarCollapsed ? "已收起 →" : "展开中 →"}</span>
        </button>
      </section>

      <section className={SECTION}>
        <p className="typeless-kicker">Runtime</p>
        <h2 className="typeless-heading mt-1 text-[28px]">后端与工作区</h2>
        <p className="typeless-muted mt-2 text-sm leading-6">
          以下信息来自 <code className="text-ink">GET /health</code>，与 Agent 使用同一 API 进程。
        </p>
        {health?.status === "ok" ? (
          <div className="typeless-panel-soft mt-4 space-y-2 px-4 py-3 text-sm">
            <p className="text-ink dark:text-onDark">
              <span className="typeless-muted">模型：</span> {health.model ?? "—"}
            </p>
            <p className="break-all text-ink dark:text-onDark">
              <span className="typeless-muted">工作区：</span> {health.workspace ?? "—"}
            </p>
          </div>
        ) : (
          <p className="mt-4 rounded-xl border border-warn/40 bg-warn/10 px-4 py-3 text-sm text-ink dark:text-onDark">
            未连接 API。请运行 <code className="rounded bg-[rgba(255,250,246,0.26)] px-1">uniflo serve</code>{" "}
            （默认端口 8900），并确保本页通过 Vite 代理访问后端。
          </p>
        )}
      </section>

      <section className={SECTION}>
        <p className="typeless-kicker">AI</p>
        <h2 className="typeless-heading mt-1 text-[28px]">AI 选项</h2>
        <div className={`${SETTING_ROW} mt-4`}>
          <div className="min-w-0 flex-1">
            <p className="font-medium text-ink dark:text-onDark">主动建议</p>
            <p className="typeless-muted text-xs">AI 建议快捷短语</p>
          </div>
          <div className="flex shrink-0 items-center">
            <Toggle
              checked={proactiveSuggestions}
              onChange={setProactiveSuggestions}
              ariaLabel="主动建议"
            />
          </div>
        </div>
        <div className={`${SETTING_ROW} mt-2`}>
          <div className="min-w-0 flex-1">
            <p className="font-medium text-ink dark:text-onDark">语音输入</p>
            <p className="typeless-muted text-xs">浏览器麦克风</p>
          </div>
          <div className="flex shrink-0 items-center">
            <Toggle checked={voiceInput} onChange={setVoiceInput} ariaLabel="语音输入" />
          </div>
        </div>
      </section>

      <section className={SECTION}>
        <p className="typeless-kicker">Notice</p>
        <h2 className="typeless-heading mt-1 text-[28px]">通知</h2>
        <div className={`${SETTING_ROW} mt-4`}>
          <div className="min-w-0 flex-1">
            <p className="font-medium leading-snug text-ink dark:text-onDark">桌面通知</p>
            <p className="typeless-muted text-xs">由浏览器控制；与后端推送无关。</p>
          </div>
          <div className="flex shrink-0 items-center">
            <Toggle checked={desktopAlerts} onChange={setDesktopAlerts} ariaLabel="桌面通知" />
          </div>
        </div>
        <p className="typeless-muted mt-4 text-center text-xs">Uniflo Web · 本地前端</p>
      </section>
    </div>
  );
}
