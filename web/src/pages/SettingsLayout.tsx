import { NavLink, Outlet } from "react-router-dom";

const SUB = [
  { to: "/settings", end: true, label: "常规" },
  { to: "/settings/edit", end: false, label: "安全编辑" },
  { to: "/settings/health", end: false, label: "磁盘健康" },
  { to: "/settings/memory", end: false, label: "记忆" },
  { to: "/settings/integrations", end: false, label: "集成" },
] as const;

export function SettingsLayout({ toast }: { toast: (m: string, t?: "ok" | "err" | "info") => void }) {
  return (
    <div className="mx-auto max-w-5xl space-y-6" data-uniflo-settings>
      <h1 className="text-2xl font-bold text-ink dark:text-goldNight-bright">设置</h1>

      <div className="flex flex-col gap-6 lg:flex-row lg:items-start">
        <nav className="flex shrink-0 flex-row flex-wrap gap-2 lg:w-44 lg:flex-col lg:gap-1">
          {SUB.map((item) => (
            <NavLink
              key={item.to + String(item.end)}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                [
                  "rounded-xl px-3 py-2 text-sm font-medium transition",
                  isActive
                    ? "bg-surfaceSoft text-brand dark:bg-night-soft"
                    : "text-ink-muted hover:bg-surface-card hover:text-ink dark:text-goldNight-muted dark:hover:bg-night-soft dark:hover:text-goldNight-bright",
                ].join(" ")
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="min-w-0 flex-1">
          <Outlet context={{ toast }} />
        </div>
      </div>
    </div>
  );
}
