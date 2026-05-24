import { NavLink } from "react-router-dom";
import { BrandMark } from "./BrandMark";
import {
  UniFloIconPaperclip,
  UniFloIconSettings,
  UniFloIconWorkspace,
} from "./UniFloIcons";

const MOBILE = [
  { to: "/chat", label: "Chat", kind: "brand" as const },
  { to: "/workspace", label: "Workspace", kind: "route" as const, Icon: UniFloIconWorkspace },
  { to: "/file-hub", label: "Files", kind: "route" as const, Icon: UniFloIconPaperclip },
  { to: "/settings", label: "Settings", kind: "route" as const, Icon: UniFloIconSettings },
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
                : item.to === "/file-hub"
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
