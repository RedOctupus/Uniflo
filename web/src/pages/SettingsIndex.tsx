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
        <h2 className="typeless-heading mt-1 text-[28px]">Appearance</h2>
        <button
          type="button"
          className={`${SETTING_ROW} mt-4`}
          onClick={() => {
            const order: Array<"system" | "light" | "dark"> = ["system", "light", "dark"];
            const i = order.indexOf(
              theme === "system" || theme === "light" || theme === "dark" ? theme : "system",
            );
            setTheme(order[(i + 1) % order.length]);
            toast("Theme mode updated", "ok");
          }}
        >
          <span className="font-medium text-ink dark:text-onDark">Theme</span>
          <span className="typeless-muted text-sm">
            {theme === "system" ? "Follow System" : theme === "dark" ? "Always On" : "Always Off"} →
          </span>
        </button>
      </section>

      <section className={SECTION}>
        <p className="typeless-kicker">Runtime</p>
        <h2 className="typeless-heading mt-1 text-[28px]">Backend and Workspace</h2>
        <p className="typeless-muted mt-2 text-sm leading-6">
          This information comes from <code className="text-ink">GET /health</code> and uses the same API process as the agent.
        </p>
        {health?.status === "ok" ? (
          <div className="typeless-panel-soft mt-4 space-y-2 px-4 py-3 text-sm">
            <p className="text-ink dark:text-onDark">
              <span className="typeless-muted">Model:</span> {health.model ?? "—"}
            </p>
            <p className="break-all text-ink dark:text-onDark">
              <span className="typeless-muted">Workspace:</span> {health.workspace ?? "—"}
            </p>
          </div>
        ) : (
          <p className="mt-4 rounded-xl border border-warn/40 bg-warn/10 px-4 py-3 text-sm text-ink dark:text-onDark">
            API is not connected. Run <code className="rounded bg-[rgba(255,250,246,0.26)] px-1">uniflo serve</code>{" "}
            (default port 8900) and make sure this page reaches the backend through the Vite proxy.
          </p>
        )}
      </section>

      <section className={SECTION}>
        <p className="typeless-kicker">AI</p>
        <h2 className="typeless-heading mt-1 text-[28px]">AI Options</h2>
        <div className={`${SETTING_ROW} mt-4`}>
          <div className="min-w-0 flex-1">
            <p className="font-medium text-ink dark:text-onDark">Proactive Suggestions</p>
            <p className="typeless-muted text-xs">Show AI-suggested quick prompts</p>
          </div>
          <div className="flex shrink-0 items-center">
            <Toggle
              checked={proactiveSuggestions}
              onChange={setProactiveSuggestions}
              ariaLabel="Proactive suggestions"
            />
          </div>
        </div>
        <div className={`${SETTING_ROW} mt-2`}>
          <div className="min-w-0 flex-1">
            <p className="font-medium text-ink dark:text-onDark">Voice Input</p>
            <p className="typeless-muted text-xs">Browser microphone</p>
          </div>
          <div className="flex shrink-0 items-center">
            <Toggle checked={voiceInput} onChange={setVoiceInput} ariaLabel="Voice input" />
          </div>
        </div>
      </section>

      <section className={SECTION}>
        <p className="typeless-kicker">Notice</p>
        <h2 className="typeless-heading mt-1 text-[28px]">Notifications</h2>
        <div className={`${SETTING_ROW} mt-4`}>
          <div className="min-w-0 flex-1">
            <p className="font-medium leading-snug text-ink dark:text-onDark">Desktop Notifications</p>
            <p className="typeless-muted text-xs">Controlled by the browser; unrelated to backend push.</p>
          </div>
          <div className="flex shrink-0 items-center">
            <Toggle checked={desktopAlerts} onChange={setDesktopAlerts} ariaLabel="Desktop notifications" />
          </div>
        </div>
        <p className="typeless-muted mt-4 text-center text-xs">Uniflo Web · Local Frontend</p>
      </section>
    </div>
  );
}
