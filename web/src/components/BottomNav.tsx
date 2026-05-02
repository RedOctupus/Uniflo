import { NavLink } from "react-router-dom";

const MOBILE = [
  { to: "/", label: "AI", glyph: "◆" },
  { to: "/storage", label: "存储", glyph: "▰" },
  { to: "/search", label: "搜索", glyph: "◈" },
  { to: "/summarize", label: "摘要", glyph: "▶" },
  { to: "/settings", label: "设置", glyph: "◑" },
] as const;

export function BottomNav() {
  return (
    <nav className="fixed bottom-0 left-0 right-0 z-50 flex border-t border-surface-border bg-white/95 px-1 py-2 backdrop-blur dark:bg-ink md:hidden">
      {MOBILE.map((item) => (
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
          className={({ isActive }) =>
            [
              "flex flex-1 flex-col items-center gap-0.5 rounded-lg py-1 text-[10px] font-medium",
              isActive ? "text-brand" : "text-ink-muted",
            ].join(" ")
          }
        >
          <span className="text-lg">{item.glyph}</span>
          {item.label}
        </NavLink>
      ))}
    </nav>
  );
}
