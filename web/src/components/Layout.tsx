import { useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { BottomNav } from "./BottomNav";
import { Sidebar } from "./Sidebar";
import { AIHome } from "@/pages/AIHome";

/** Workspace v3: atmospheric glass canvas, warm afternoon by default and deep space violet at night. */
const AI_HOME_CANVAS =
  "bg-[#f8eee7] bg-[radial-gradient(ellipse_82%_64%_at_0%_0%,rgba(255,239,218,0.84),transparent_58%),radial-gradient(ellipse_74%_58%_at_78%_2%,rgba(244,207,205,0.62),transparent_62%),radial-gradient(ellipse_68%_58%_at_102%_74%,rgba(230,221,214,0.52),transparent_58%),linear-gradient(135deg,#fbf1e6_0%,#f6e1df_47%,#f3e8e1_100%)] dark:bg-[#060818] dark:[background-image:radial-gradient(ellipse_70%_52%_at_8%_0%,rgba(48,28,110,0.50),transparent_54%),radial-gradient(ellipse_60%_45%_at_90%_8%,rgba(90,24,80,0.30),transparent_56%),radial-gradient(ellipse_50%_38%_at_55%_90%,rgba(20,16,72,0.40),transparent_60%),linear-gradient(165deg,#080b1e_0%,#060818_40%,#04060e_100%)]";

export function Layout({ onNotify }: { onNotify: (msg: string, tone?: "ok" | "err" | "info") => void }) {
  const { pathname } = useLocation();
  const isAiHome = pathname === "/chat" || pathname === "/welcome";
  const isWelcome = pathname === "/welcome";
  const [sidebarCollapsed, setSidebarCollapsed] = useState(() => {
    try { return localStorage.getItem("sidebar_collapsed") === "1"; } catch { return false; }
  });

  const toggleSidebar = () => {
    setSidebarCollapsed((prev) => {
      const next = !prev;
      try { localStorage.setItem("sidebar_collapsed", next ? "1" : "0"); } catch { /* ignore */ }
      return next;
    });
  };

  return (
    <div className={`relative flex h-full min-h-[100dvh] ${AI_HOME_CANVAS}`}>
      <Sidebar onNotify={onNotify} collapsed={sidebarCollapsed} onToggleCollapse={toggleSidebar} />
      <div className="relative z-10 flex h-full min-w-0 flex-1 flex-col pb-16 md:pb-0">
        {/* 常驻挂载聊天页：避免因 `<Outlet>` 卸载导致 SSE fetch 断开（dev 代理上会触发上游 chunked 不完整） */}
        <main
          className={
            isAiHome
              ? "relative z-10 flex h-full flex-1 flex-col overflow-y-auto p-3 md:p-4 scrollbar-transparent"
              : "hidden"
          }
          aria-hidden={isAiHome ? undefined : true}
        >
          <AIHome toast={onNotify} forceConversation welcomeCover={isWelcome} />
        </main>
        <main
          className={
            isAiHome
              ? "hidden"
              : "relative z-10 min-h-0 flex-1 overflow-y-auto p-4 md:p-6 scrollbar-transparent"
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
