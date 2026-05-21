import { NavLink, Outlet } from "react-router-dom";

const SUB = [
  { to: "/settings", end: true, label: "General" },
  { to: "/settings/runtime", end: false, label: "Runtime" },
  { to: "/settings/cron", end: false, label: "Scheduled Tasks" },
  { to: "/settings/library", end: false, label: "Library" },
  { to: "/settings/account", end: false, label: "Account Security" },
  { to: "/settings/devices", end: false, label: "Storage Devices" },
  { to: "/settings/sessions", end: false, label: "Session History" },
  { to: "/settings/edit", end: false, label: "Safe Edit" },
  { to: "/settings/local-permissions", end: false, label: "Local Permissions" },
  { to: "/settings/health", end: false, label: "Disk Health" },
  { to: "/settings/organize", end: false, label: "Desktop Organize" },
  { to: "/settings/memory", end: false, label: "Memory" },
  { to: "/settings/skills", end: false, label: "Second-Level Skills" },
  { to: "/settings/integrations", end: false, label: "Integrations" },
] as const;

export function SettingsLayout({ toast }: { toast: (m: string, t?: "ok" | "err" | "info") => void }) {
  return (
    <div className="typeless-page space-y-5">
      <header className="typeless-shell px-5 py-5 md:px-7">
        <p className="typeless-kicker">Settings</p>
        <h1 className="typeless-heading mt-2 text-[34px] md:text-[42px]">Settings</h1>
      </header>

      <div className="typeless-shell flex flex-col gap-5 p-4 md:p-5">
        <nav className="flex flex-row flex-wrap gap-x-5 gap-y-2">
          {SUB.map((item) => (
            <NavLink
              key={item.to + String(item.end)}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                [
                  "px-1 py-2 text-sm font-semibold",
                  isActive
                    ? "typeless-tab-active"
                    : "typeless-tab",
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
