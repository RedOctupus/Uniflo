import { Navigate, Route, Routes } from "react-router-dom";
import { ChatSessionProvider } from "@/context/ChatSessionContext";
import { AppStateProvider, useAppState } from "@/context/AppState";
import { Layout } from "@/components/Layout";
import { ToastHost } from "@/components/ToastHost";
import { useToast } from "@/hooks/useToast";
import { AIHome } from "@/pages/AIHome";
import { Storage } from "@/pages/Storage";
import { SmartSearch } from "@/pages/SmartSearch";
import { Summarize } from "@/pages/Summarize";
import { SafeEdit } from "@/pages/SafeEdit";
import { DriveHealth } from "@/pages/DriveHealth";
import { Memory } from "@/pages/Memory";
import { SettingsLayout } from "@/pages/SettingsLayout";
import { SettingsIndex } from "@/pages/SettingsIndex";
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
            <Route path="/storage" element={<Storage toast={push} />} />
            <Route path="/drive" element={<Navigate to="/storage" replace />} />
            <Route path="/organize" element={<Navigate to="/storage" replace />} />
            <Route path="/search" element={<SmartSearch />} />
            <Route path="/summarize" element={<Summarize toast={push} />} />
            <Route path="/settings" element={<SettingsLayout toast={push} />}>
              <Route index element={<SettingsIndex />} />
              <Route path="edit" element={<SafeEdit />} />
              <Route path="health" element={<DriveHealth />} />
              <Route path="memory" element={<Memory />} />
              <Route path="integrations" element={<Integrations />} />
            </Route>
            <Route path="/safe-edit" element={<Navigate to="/settings/edit" replace />} />
            <Route path="/health" element={<Navigate to="/settings/health" replace />} />
            <Route path="/memory" element={<Navigate to="/settings/memory" replace />} />
            <Route path="/integrations" element={<Navigate to="/settings/integrations" replace />} />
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
      <ChatSessionProvider>
        <Shell />
      </ChatSessionProvider>
    </AppStateProvider>
  );
}
