import { useCallback, useEffect, useMemo, useState } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { ChatSessionProvider, useChatSession } from "@/context/ChatSessionContext";
import { ChatStreamProvider } from "@/context/ChatStreamContext";
import { AppStateProvider, useAppState } from "@/context/AppState";
import { Layout } from "@/components/Layout";
import { ProtectedRoute } from "@/components/ProtectedRoute";
import { ToastHost } from "@/components/ToastHost";
import { WorkspaceChangeModal } from "@/components/WorkspaceChangeModal";
import { useToast } from "@/hooks/useToast";
import {
  useWorkspaceLedgerFingerprintWatch,
  type WorkspaceLedgerNotice,
} from "@/hooks/useWorkspaceLedgerFingerprintWatch";
import { useGithubIssuePoll } from "@/hooks/useGithubIssuePoll";
import { fetchRuntimeStatus } from "@/lib/api";
import { resolveDbmsUiAuthScope } from "@/lib/dbmsUiScope";
import type { DbmsUiAuthScope } from "@/types/dbms";
import { getTaskWorkspaceBinding } from "@/lib/sessionTaskWorkspace";
import { Workspace } from "@/pages/Workspace";
import { FileHub } from "@/pages/Storage";
import { Organize } from "@/pages/Organize";
import { SafeEdit } from "@/pages/SafeEdit";
import { LocalPermissions } from "@/pages/LocalPermissions";
import { DriveHealth } from "@/pages/DriveHealth";
import { Memory } from "@/pages/Memory";
import { SettingsLayout } from "@/pages/SettingsLayout";
import { SettingsIndex } from "@/pages/SettingsIndex";
import { SettingsRuntime } from "@/pages/SettingsRuntime";
import { CronTasks } from "@/pages/CronTasks";
import { Integrations } from "@/pages/Integrations";
import { Register } from "@/pages/Register";
import { SessionDetail } from "@/pages/SessionDetail";
import { Sessions } from "@/pages/Sessions";
import { SettingsAccount } from "@/pages/SettingsAccount";
import { StorageDevices } from "@/pages/StorageDevices";
import { Login } from "@/pages/Login";
import { LogoPreview } from "@/pages/LogoPreview";
import { AppMarket } from "@/pages/AppMarket";
import { SkillsManage } from "@/pages/SkillsManage";
import { MCPManage } from "@/pages/MCPManage";
import { CustomCursor } from "@/components/CustomCursor";

/** Index route：`AIHome` 由 `Layout` 常驻挂载；此处仅占位以使 `<Outlet />` 合法。 */
function ChatOutletAnchor() {
  return null;
}

/** 旧版资料库入口重定向到 File Hub 内的馆藏子视图。 */
export function legacyLibraryRedirectTarget(pathname: string, search = "", hash = ""): string {
  const prefix = pathname.startsWith("/settings/library") ? "/settings/library" : "/library";
  const tail = pathname === prefix ? "" : pathname.slice(prefix.length);
  return `/file-hub/library${tail}${search}${hash}`;
}

export function legacyStorageRedirectTarget(pathname: string, search = "", hash = ""): string {
  const tail = pathname === "/storage" ? "/browse" : pathname.slice("/storage".length);
  const normalized = tail === "/cloud" ? "/mounted" : tail;
  return `/file-hub${normalized}${search}${hash}`;
}

function LegacyLibraryRedirect() {
  const { pathname, search, hash } = useLocation();
  return <Navigate to={legacyLibraryRedirectTarget(pathname, search, hash)} replace />;
}

function LegacyStorageRedirect() {
  const { pathname, search, hash } = useLocation();
  return <Navigate to={legacyStorageRedirectTarget(pathname, search, hash)} replace />;
}

function Shell() {
  const toast = useToast();
  const push = toast.push;
  const { workspaceLedgerAlerts, desktopAlerts } = useAppState();
  const { sessionId } = useChatSession();
  const sessionTaskWorkspaceId = useMemo(() => getTaskWorkspaceBinding(sessionId), [sessionId]);
  const [workspaceNotice, setWorkspaceNotice] = useState<WorkspaceLedgerNotice | null>(null);
  const [workspaceNoticeOpen, setWorkspaceNoticeOpen] = useState(false);
  const [uiScope, setUiScope] = useState<DbmsUiAuthScope>("off");
  const [dbmsEnabled, setDbmsEnabled] = useState(false);

  const onWorkspaceLedgerNotice = useCallback((payload: WorkspaceLedgerNotice) => {
    setWorkspaceNotice(payload);
    setWorkspaceNoticeOpen(true);
  }, []);

  useWorkspaceLedgerFingerprintWatch({
    enabled: workspaceLedgerAlerts,
    pollMs: 5000,
    sessionTaskWorkspaceId,
    onNotice: onWorkspaceLedgerNotice,
  });

  useGithubIssuePoll({
    sessionId,
    toast: push,
    desktopAlertsEnabled: desktopAlerts,
  });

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
  const organizeEl =
    uiScope === "settings" || dbmsEnabled ? (
      <ProtectedRoute>
        <Organize />
      </ProtectedRoute>
    ) : (
      <Organize />
    );
  const localPermissionsEl =
    uiScope === "settings" || dbmsEnabled ? (
      <ProtectedRoute>
        <LocalPermissions />
      </ProtectedRoute>
    ) : (
      <LocalPermissions />
    );
  const fileHubEl = dbmsEnabled ? (
    <ProtectedRoute>
      <FileHub toast={push} />
    </ProtectedRoute>
  ) : (
    <FileHub toast={push} />
  );

  return (
    <div className="flex h-full min-h-0 flex-col">
      <CustomCursor />
      <div className="min-h-0 flex-1">
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route element={layoutEl}>
            <Route index element={<Navigate to="/welcome" replace />} />
            <Route path="/chat" element={<ChatOutletAnchor />} />
            <Route path="/welcome" element={<ChatOutletAnchor />} />
            <Route path="/library/*" element={<LegacyLibraryRedirect />} />
            <Route path="/workspace" element={<Workspace toast={push} />} />
            <Route path="/file-hub/*" element={fileHubEl} />
            <Route path="/storage/*" element={<LegacyStorageRedirect />} />
            <Route path="/drive" element={<Navigate to="/file-hub/mounted" replace />} />
            <Route path="/organize" element={<Navigate to="/file-hub/organize" replace />} />
            <Route path="/search" element={<Navigate to="/file-hub/search" replace />} />
            <Route path="/market" element={<AppMarket toast={push} />} />
            <Route path="/summarize" element={<Navigate to="/file-hub/summarize" replace />} />
            <Route path="/settings" element={<SettingsLayout toast={push} />}>
              <Route index element={<SettingsIndex />} />
              <Route path="runtime" element={<SettingsRuntime />} />
              <Route path="cron" element={<CronTasks />} />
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
              <Route path="local-permissions" element={localPermissionsEl} />
              <Route path="health" element={<DriveHealth />} />
              <Route path="organize" element={organizeEl} />
              <Route path="memory" element={<Memory />} />
              <Route path="skills" element={<SkillsManage />} />
              <Route path="mcp" element={<MCPManage toast={push} />} />
              <Route path="integrations" element={<Integrations />} />
              <Route path="library/*" element={<LegacyLibraryRedirect />} />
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
            <Route path="/logo-preview" element={<LogoPreview />} />
          </Route>
        </Routes>
      </div>
      <WorkspaceChangeModal
        open={workspaceNoticeOpen}
        notice={workspaceNotice}
        onDismiss={() => setWorkspaceNoticeOpen(false)}
      />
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
