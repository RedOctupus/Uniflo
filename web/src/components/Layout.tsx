import { Outlet, useLocation } from "react-router-dom";
import { BottomNav } from "./BottomNav";
import { Sidebar } from "./Sidebar";
import BlinkingAsciiDots from "./BlinkingAsciiDots";
import { useAppState } from "@/context/AppState";
import { AIHome } from "@/pages/AIHome";

/** Light: grey canvas + peach/coral wash + buttercream corner + sage whisper. Dark: near-flat black with whisper lift. */
const AI_HOME_CANVAS =
  "bg-cream bg-[radial-gradient(ellipse_95%_65%_at_50%_-18%,rgba(142,114,104,0.12),transparent_55%),radial-gradient(ellipse_72%_52%_at_96%_12%,rgba(125,143,122,0.07),transparent_50%),radial-gradient(ellipse_55%_40%_at_18%_92%,rgba(249,240,209,0.42),transparent_60%),linear-gradient(180deg,#f2f2f2_0%,#ebe8e5_100%)] dark:bg-night dark:bg-[radial-gradient(ellipse_110%_70%_at_50%_-25%,rgba(255,255,255,0.04),transparent_45%),linear-gradient(180deg,#000000_0%,#050505_100%)]";

export function Layout({ onNotify }: { onNotify: (msg: string, tone?: "ok" | "err" | "info") => void }) {
  const { pathname } = useLocation();
  const { resolvedDark } = useAppState();
  const isAiHome = pathname === "/";

  /** BlinkingAsciiDots: warm dots in light; very low-contrast grey on black so texture stays quiet. */
  const particleRgb = resolvedDark ? "160, 155, 148" : "133, 120, 108";

  return (
    <div className={`relative flex h-full min-h-0 ${AI_HOME_CANVAS}`}>
      <BlinkingAsciiDots
        backgroundColor="transparent"
        textColor={particleRgb}
        density={0.85}
        animationSpeed={0.55}
        removeWaveLine={true}
      />
      <Sidebar onNotify={onNotify} />
      <div className="relative z-10 flex min-h-0 min-w-0 flex-1 flex-col pb-16 md:pb-0">
        {/* 常驻挂载聊天页：避免因 `<Outlet>` 卸载导致 SSE fetch 断开（dev 代理上会触发上游 chunked 不完整） */}
        <main
          className={
            isAiHome
              ? "relative z-10 flex min-h-0 flex-1 flex-col overflow-y-auto p-3 md:p-4"
              : "hidden"
          }
          aria-hidden={isAiHome ? undefined : true}
        >
          <AIHome toast={onNotify} />
        </main>
        <main
          className={
            isAiHome
              ? "hidden"
              : "relative z-10 min-h-0 flex-1 overflow-y-auto p-4 md:p-6"
          }
          aria-hidden={isAiHome ? true : undefined}
        >
          <Outlet />
        </main>
      </div>
      <BottomNav />
    </div>
  );
}
