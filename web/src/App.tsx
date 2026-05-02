import { Route, Routes } from "react-router-dom";
import { AppStateProvider, useAppState } from "@/context/AppState";
import { Layout } from "@/components/Layout";
import { ToastHost } from "@/components/ToastHost";
import { useToast } from "@/hooks/useToast";
import { AIHome } from "@/pages/AIHome";
import { MyDrive } from "@/pages/MyDrive";
import { SmartSearch } from "@/pages/SmartSearch";
import { Organize } from "@/pages/Organize";
import { Summarize } from "@/pages/Summarize";
import { SafeEdit } from "@/pages/SafeEdit";
import { DriveHealth } from "@/pages/DriveHealth";
import { Memory } from "@/pages/Memory";
import { Settings } from "@/pages/Settings";
import { Integrations } from "@/pages/Integrations";

function ApiBanner() {
  const { apiConnected } = useAppState();
  if (apiConnected === null) return null;
  return (
    <div
      className={
        apiConnected
          ? "border-b border-success/30 bg-success/10 px-4 py-2 text-center text-xs font-medium text-success"
          : "border-b border-warn/40 bg-warn/15 px-4 py-2 text-center text-xs font-medium text-ink"
      }
    >
      {apiConnected
        ? "API 已连接：AI Home 可使用流式对话（uniflo serve）。"
        : "未检测到 API：请安装 API 依赖后运行 uniflo serve（默认端口 8900）。"}
    </div>
  );
}

function Shell() {
  const toast = useToast();
  const push = (m: string, t?: "ok" | "err" | "info") => toast.push(m, t);

  return (
    <div className="flex h-full min-h-0 flex-col">
      <ApiBanner />
      <div className="min-h-0 flex-1">
        <Routes>
          <Route element={<Layout onNotify={push} />}>
            <Route path="/" element={<AIHome toast={push} />} />
            <Route path="/drive" element={<MyDrive />} />
            <Route path="/search" element={<SmartSearch />} />
            <Route path="/organize" element={<Organize toast={push} />} />
            <Route path="/summarize" element={<Summarize toast={push} />} />
            <Route path="/safe-edit" element={<SafeEdit toast={push} />} />
            <Route path="/health" element={<DriveHealth toast={push} />} />
            <Route path="/memory" element={<Memory toast={push} />} />
            <Route path="/integrations" element={<Integrations toast={push} />} />
            <Route path="/settings" element={<Settings toast={push} />} />
          </Route>
        </Routes>
      </div>
      <ToastHost items={toast.items} onDismiss={toast.dismiss} />
    </div>
  );
}

export default function App() {
  return (
    <AppStateProvider>
      <Shell />
    </AppStateProvider>
  );
}
