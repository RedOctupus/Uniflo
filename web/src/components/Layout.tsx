import { Outlet } from "react-router-dom";
import { BottomNav } from "./BottomNav";
import { RightSidebar } from "./RightSidebar";
import { Sidebar } from "./Sidebar";
import { TopBar } from "./TopBar";

export function Layout({ onNotify }: { onNotify: (msg: string, tone?: "ok" | "err" | "info") => void }) {
  return (
    <div className="flex h-full min-h-0 bg-white dark:bg-[#0f1115]">
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col pb-16 md:pb-0">
        <TopBar onNotify={onNotify} />
        <main className="min-h-0 flex-1 overflow-y-auto p-4 md:p-6">
          <Outlet />
        </main>
      </div>
      <RightSidebar />
      <BottomNav />
    </div>
  );
}
