import { NavLink, Outlet } from "react-router-dom";

const SUB = [
  { to: "/settings", end: true, label: "常规" },
  { to: "/settings/runtime", end: false, label: "运行时" },
  { to: "/settings/cron", end: false, label: "定时任务" },
  { to: "/settings/library", end: false, label: "资料库" },
  { to: "/settings/account", end: false, label: "账号安全" },
  { to: "/settings/devices", end: false, label: "存储设备" },
  { to: "/settings/sessions", end: false, label: "会话历史" },
  { to: "/settings/edit", end: false, label: "安全编辑" },
  { to: "/settings/health", end: false, label: "磁盘健康" },
  { to: "/settings/organize", end: false, label: "桌面整理" },
  { to: "/settings/memory", end: false, label: "记忆" },
  { to: "/settings/skills", end: false, label: "二级技能" },
  { to: "/settings/integrations", end: false, label: "集成" },
] as const;

export function SettingsLayout({ toast }: { toast: (m: string, t?: "ok" | "err" | "info") => void }) {
  return (
    <div className="typeless-page space-y-5">
      <header className="typeless-shell px-5 py-5 md:px-7">
        <p className="typeless-kicker">Settings</p>
        <h1 className="typeless-heading mt-2 text-[34px] md:text-[42px]">设置</h1>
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
