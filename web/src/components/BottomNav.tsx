import { NavLink } from "react-router-dom";
import { BrandMark } from "./BrandMark";
import {
  UniFloIconPaperclip,
  UniFloIconSettings,
  UniFloIconSummarize,
  UniFloIconWorkspace,
} from "./UniFloIcons";

const MOBILE = [
  { to: "/chat", label: "对话", kind: "brand" as const },
  { to: "/workspace", label: "工作台", kind: "route" as const, Icon: UniFloIconWorkspace },
  { to: "/storage", label: "文件", kind: "route" as const, Icon: UniFloIconPaperclip },
  { to: "/summarize", label: "提炼", kind: "route" as const, Icon: UniFloIconSummarize },
  { to: "/settings", label: "调校", kind: "route" as const, Icon: UniFloIconSettings },
] as const;

export function BottomNav() {
  return (
    <nav className="fixed bottom-0 left-0 right-0 z-50 flex border-t border-warmBorder bg-cream px-1 py-2 dark:border-night-border panel-night md:hidden">
      {MOBILE.map((item) => (
        <NavLink
          key={item.to}
          to={item.to}
          end={
            item.to === "/chat"
              ? true
              : item.to === "/settings"
                ? false
                : item.to === "/storage"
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
          {({ isActive }) => (
            <>
              <span className="flex h-7 items-center justify-center text-charcoal dark:text-onDark">
                {item.kind === "brand" ? (
                  <BrandMark className="h-6 w-6" />
                ) : (
                  <span className={[!isActive ? "opacity-[0.72]" : "", "inline-flex"].filter(Boolean).join(" ")}>
                    <item.Icon className="h-6 w-6" />
                  </span>
                )}
              </span>
              {item.label}
            </>
          )}
        </NavLink>
      ))}
    </nav>
  );
}
