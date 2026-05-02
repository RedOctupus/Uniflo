import { NavLink } from "react-router-dom";
import { useAppState } from "@/context/AppState";
import { useWorkspaceDiskPercent } from "@/hooks/useWorkspaceStats";
import { StorageRing } from "./StorageRing";

const NAV = [
  { to: "/", label: "AI", title: "AI 对话", glyph: "◆" },
  { to: "/storage", label: "存储", title: "存储", glyph: "▰" },
  { to: "/search", label: "搜索", title: "智能搜索", glyph: "◈" },
  { to: "/summarize", label: "摘要", title: "音视频摘要", glyph: "▶" },
  { to: "/settings", label: "设置", title: "设置", glyph: "◑" },
] as const;

export function Sidebar() {
  const { sidebarCollapsed } = useAppState();
  const diskPct = useWorkspaceDiskPercent();
  const w = sidebarCollapsed ? "md:w-[72px]" : "md:w-[200px]";

  return (
    <aside
      className={`hidden shrink-0 flex-col border-r border-surface-border bg-white px-2 py-4 dark:bg-ink md:flex ${w}`}
    >
      <div className="mb-4 px-2">
        <div className="text-xs font-semibold tracking-wide text-brand">◆ Uniflo</div>
        {!sidebarCollapsed && (
          <p className="mt-1 text-[11px] leading-snug text-ink-muted">个人云端 AI</p>
        )}
      </div>
      <nav className="flex flex-1 flex-col gap-1">
        {NAV.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={
              item.to === "/"
                ? true
                : item.to === "/settings"
                  ? false
                  : true
            }
            title={item.title}
            className={({ isActive }) =>
              [
                "flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition",
                isActive
                  ? "bg-brand/10 text-brand"
                  : "text-ink-muted hover:bg-surface-card hover:text-ink",
                sidebarCollapsed ? "justify-center px-2" : "",
              ].join(" ")
            }
          >
            <span className="w-5 text-center text-base text-brand">{item.glyph}</span>
            {!sidebarCollapsed && <span>{item.label}</span>}
          </NavLink>
        ))}
      </nav>
      <StorageRing pct={diskPct ?? 0} />
    </aside>
  );
}
