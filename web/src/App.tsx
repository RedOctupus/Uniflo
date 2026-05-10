import { useEffect, useState } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { ChatSessionProvider } from "@/context/ChatSessionContext";
import { ChatStreamProvider } from "@/context/ChatStreamContext";
import { AppStateProvider, useAppState } from "@/context/AppState";
import { Layout } from "@/components/Layout";
import { ProtectedRoute } from "@/components/ProtectedRoute";
import { ToastHost } from "@/components/ToastHost";
import { useToast } from "@/hooks/useToast";
import { fetchRuntimeStatus } from "@/lib/api";
import { resolveDbmsUiAuthScope } from "@/lib/dbmsUiScope";
import type { DbmsUiAuthScope } from "@/types/dbms";
import { AIHome } from "@/pages/AIHome";
import { Library } from "@/pages/Library";
import { Storage } from "@/pages/Storage";
import { Workspace } from "@/pages/Workspace";
import { Organize } from "@/pages/Organize";
import { Summarize } from "@/pages/Summarize";
import { SafeEdit } from "@/pages/SafeEdit";
import { DriveHealth } from "@/pages/DriveHealth";
import { Memory } from "@/pages/Memory";
import { SettingsLayout } from "@/pages/SettingsLayout";
import { SettingsIndex } from "@/pages/SettingsIndex";
import { Register } from "@/pages/Register";
import { SessionDetail } from "@/pages/SessionDetail";
import { Sessions } from "@/pages/Sessions";
import { SettingsAccount } from "@/pages/SettingsAccount";
import { StorageDevices } from "@/pages/StorageDevices";
import { Login } from "@/pages/Login";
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
  const [uiScope, setUiScope] = useState<DbmsUiAuthScope>("off");
  const [dbmsEnabled, setDbmsEnabled] = useState(false);

  useEffect(() => {
    let alive = true;
    void (async () => {
      const st = await fetchRuntimeStatus();
      if (!alive) return;
      const merged = resolveDbmsUiAuthScope(import.meta.env.VITE_DBMS_AUTH_SCOPE, st?.dbms?.ui_auth_scope);
      setUiScope(merged);
      setDbmsEnabled(Boolean(st?.dbms?.enabled));
    })();
    return () => {
      alive = false;
    };
  }, []);

  const layout = <Layout onNotify={push} />;
  const layoutEl = uiScope === "full" ? <ProtectedRoute>{layout}</ProtectedRoute> : layout;
  const libraryEl = dbmsEnabled ? (
    <ProtectedRoute>
      <Library toast={push} />
    </ProtectedRoute>
  ) : (
    <Library toast={push} />
  );
  const organizeEl =
    uiScope === "settings" || dbmsEnabled ? (
      <ProtectedRoute>
        <Organize />
      </ProtectedRoute>
    ) : (
      <Organize />
    );

  return (
    <div className="flex h-full min-h-0 flex-col">
      <ApiBanner />
      <div className="min-h-0 flex-1">
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route element={layoutEl}>
            <Route path="/" element={<AIHome toast={push} />} />
            <Route path="/library/*" element={libraryEl} />
            <Route path="/workspace" element={<Workspace toast={push} />} />
            <Route path="/storage" element={<Storage toast={push} />} />
            <Route path="/drive" element={<Navigate to="/storage" replace />} />
            <Route path="/organize" element={<Navigate to="/settings/organize" replace />} />
            <Route path="/search" element={<Navigate to="/library/source-search" replace />} />
            <Route path="/summarize" element={<Summarize toast={push} />} />
            <Route path="/settings" element={<SettingsLayout toast={push} />}>
              <Route index element={<SettingsIndex />} />
              <Route
                path="account"
                element={
                  uiScope === "settings" ? (
                    <ProtectedRoute>
                      <SettingsAccount />
                    </ProtectedRoute>
                  ) : (
                    <SettingsAccount />
                  )
                }
              />
              <Route path="edit" element={<SafeEdit />} />
              <Route path="health" element={<DriveHealth />} />
              <Route path="organize" element={organizeEl} />
              <Route path="memory" element={<Memory />} />
              <Route path="integrations" element={<Integrations />} />
              <Route
                path="devices"
                element={
                  uiScope === "settings" ? (
                    <ProtectedRoute>
                      <StorageDevices />
                    </ProtectedRoute>
                  ) : (
                    <StorageDevices />
                  )
                }
              />
              <Route
                path="sessions"
                element={
                  uiScope === "settings" ? (
                    <ProtectedRoute>
                      <Sessions />
                    </ProtectedRoute>
                  ) : (
                    <Sessions />
                  )
                }
              />
              <Route
                path="sessions/:sessionId"
                element={
                  uiScope === "settings" ? (
                    <ProtectedRoute>
                      <SessionDetail />
                    </ProtectedRoute>
                  ) : (
                    <SessionDetail />
                  )
                }
              />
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
        <ChatStreamProvider>
          <Shell />
        </ChatStreamProvider>
      </ChatSessionProvider>
    </AppStateProvider>
  );
}
