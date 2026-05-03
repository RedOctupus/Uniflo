import { NavLink } from "react-router-dom";
import { BrandMark } from "./BrandMark";

const MOBILE: readonly { to: string; label: string; icon: "brand" | string }[] = [
  { to: "/", label: "AI", icon: "brand" },
  { to: "/workspace", label: "工作区", icon: "▰" },
  { to: "/search", label: "搜索", icon: "◈" },
  { to: "/summarize", label: "摘要", icon: "▶" },
  { to: "/settings", label: "设置", icon: "◑" },
];

export function BottomNav() {
  return (
    <nav className="fixed bottom-0 left-0 right-0 z-50 flex border-t border-warmBorder bg-cream px-1 py-2 dark:border-night-border panel-night md:hidden">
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
              "flex flex-1 flex-col items-center gap-0.5 rounded-btn py-1 text-[10px] font-normal",
              isActive ? "text-charcoal dark:text-onDark" : "text-caption dark:text-onDark/55",
            ].join(" ")
          }
        >
          <span className="flex h-7 items-center justify-center text-lg text-charcoal dark:text-onDark">
            {item.icon === "brand" ? <BrandMark className="h-5 w-5" /> : item.icon}
          </span>
          {item.label}
        </NavLink>
      ))}
    </nav>
  );
}
