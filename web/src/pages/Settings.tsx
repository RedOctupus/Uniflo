import { useAppState } from "@/context/AppState";
import { Toggle } from "@/components/Toggle";

export function Settings({ toast }: { toast: (m: string, t?: "ok" | "err" | "info") => void }) {
  const {
    theme,
    setTheme,
    proactiveSuggestions,
    setProactiveSuggestions,
    voiceInput,
    setVoiceInput,
    desktopAlerts,
    setDesktopAlerts,
  } = useAppState();

  return (
    <div className="mx-auto max-w-2xl space-y-8">
      <h1 className="text-2xl font-bold text-ink dark:text-white">Settings</h1>

      <section className="rounded-2xl border border-surface-border bg-white p-5 dark:bg-ink">
        <h2 className="text-lg font-semibold text-ink dark:text-white">Appearance</h2>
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
          <span className="font-medium text-ink dark:text-white">Dark Mode</span>
          <span className="text-sm text-ink-muted">
            {theme === "system" ? "Follow System" : theme === "dark" ? "Always On" : "Always Off"}{" "}
            →
          </span>
        </button>
        <button
          type="button"
          className="mt-2 flex w-full items-center justify-between rounded-xl border border-surface-border px-4 py-3 text-left hover:border-brand/40"
          onClick={() => toast("演示：侧边栏折叠策略", "info")}
        >
          <span className="font-medium text-ink dark:text-white">Sidebar Collapse</span>
          <span className="text-sm text-ink-muted">Auto-collapse →</span>
        </button>
      </section>

      <section className="rounded-2xl border border-surface-border bg-white p-5 dark:bg-ink">
        <h2 className="text-lg font-semibold text-ink dark:text-white">Cloud Connection</h2>
        {[
          { name: "Baidu Netdisk", ok: true },
          { name: "Aliyun Drive", ok: false },
          { name: "Local Folder", ok: true },
        ].map((c) => (
          <button
            key={c.name}
            type="button"
            className="mt-2 flex w-full items-center justify-between rounded-xl border border-surface-border px-4 py-3 text-left hover:border-brand/40"
            onClick={() => toast(`${c.name} 详情（演示）`, "info")}
          >
            <span className="font-medium text-ink dark:text-white">{c.name}</span>
            <span
              className={
                c.ok ? "text-xs font-semibold text-success" : "text-xs font-semibold text-ink-muted"
              }
            >
              {c.ok ? "Connected" : "Not Connected"}
            </span>
          </button>
        ))}
      </section>

      <section className="rounded-2xl border border-surface-border bg-white p-5 dark:bg-ink">
        <h2 className="text-lg font-semibold text-ink dark:text-white">AI Settings</h2>
        <div className="mt-3 flex items-center justify-between rounded-xl border border-surface-border px-4 py-3">
          <div>
            <p className="font-medium text-ink dark:text-white">Auto Organize</p>
            <p className="text-xs text-ink-muted">Organize after upload</p>
          </div>
          <span className="text-sm text-ink-muted">→</span>
        </div>
        <div className="mt-2 flex items-center justify-between rounded-xl border border-surface-border px-4 py-3">
          <div>
            <p className="font-medium text-ink dark:text-white">Proactive Suggestions</p>
            <p className="text-xs text-ink-muted">AI 主动建议卡片</p>
          </div>
          <Toggle
            checked={proactiveSuggestions}
            onChange={setProactiveSuggestions}
            ariaLabel="Proactive suggestions"
          />
        </div>
        <div className="mt-2 flex items-center justify-between rounded-xl border border-surface-border px-4 py-3">
          <div>
            <p className="font-medium text-ink dark:text-white">Voice Input</p>
            <p className="text-xs text-ink-muted">麦克风输入</p>
          </div>
          <Toggle checked={voiceInput} onChange={setVoiceInput} ariaLabel="Voice input" />
        </div>
      </section>

      <section className="rounded-2xl border border-surface-border bg-white p-5 dark:bg-ink">
        <h2 className="text-lg font-semibold text-ink dark:text-white">Notifications</h2>
        <div className="mt-3 flex items-center justify-between rounded-xl border border-surface-border px-4 py-3">
          <span className="font-medium text-ink dark:text-white">Desktop Alerts</span>
          <Toggle checked={desktopAlerts} onChange={setDesktopAlerts} ariaLabel="Desktop alerts" />
        </div>
        <button
          type="button"
          className="mt-2 flex w-full items-center justify-between rounded-xl border border-surface-border px-4 py-3 text-left hover:border-brand/40"
          onClick={() => toast("邮件报告频率（演示）", "info")}
        >
          <span className="font-medium text-ink dark:text-white">Email Reports</span>
          <span className="text-sm text-ink-muted">Every Monday →</span>
        </button>
        <p className="mt-4 text-center text-xs text-ink-muted">Uniflo v1.0 · April 2026</p>
      </section>
    </div>
  );
}
