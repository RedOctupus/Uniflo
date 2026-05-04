import { useCallback, useMemo, useState } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { ChatSessionProvider, useChatSession } from "@/context/ChatSessionContext";
import { AppStateProvider, useAppState } from "@/context/AppState";
import { Layout } from "@/components/Layout";
import { ToastHost } from "@/components/ToastHost";
import { WorkspaceChangeModal } from "@/components/WorkspaceChangeModal";
import { useToast } from "@/hooks/useToast";
import {
  useWorkspaceLedgerFingerprintWatch,
  type WorkspaceLedgerNotice,
} from "@/hooks/useWorkspaceLedgerFingerprintWatch";
import { useGithubIssuePoll } from "@/hooks/useGithubIssuePoll";
import { getTaskWorkspaceBinding } from "@/lib/sessionTaskWorkspace";
import { Workspace } from "@/pages/Workspace";
import { Storage } from "@/pages/Storage";
import { SmartSearch } from "@/pages/SmartSearch";
import { Summarize } from "@/pages/Summarize";
import { SafeEdit } from "@/pages/SafeEdit";
import { DriveHealth } from "@/pages/DriveHealth";
import { Memory } from "@/pages/Memory";
import { SettingsLayout } from "@/pages/SettingsLayout";
import { SettingsIndex } from "@/pages/SettingsIndex";
import { Integrations } from "@/pages/Integrations";
import { LogoPreview } from "@/pages/LogoPreview";
import { Welcome } from "@/pages/Welcome";
import { CustomCursor } from "@/components/CustomCursor";

/** Index route：`AIHome` 由 `Layout` 常驻挂载；此处仅占位以使 `<Outlet />` 合法。 */
function ChatOutletAnchor() {
  return null;
}

function Shell() {
  const toast = useToast();
  const push = (m: string, t?: "ok" | "err" | "info") => toast.push(m, t);
  const { workspaceLedgerAlerts, desktopAlerts } = useAppState();
  const { sessionId } = useChatSession();
  const sessionTaskWorkspaceId = useMemo(() => getTaskWorkspaceBinding(sessionId), [sessionId]);
  const [workspaceNotice, setWorkspaceNotice] = useState<WorkspaceLedgerNotice | null>(null);
  const [workspaceNoticeOpen, setWorkspaceNoticeOpen] = useState(false);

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

  return (
    <div className="flex h-full min-h-0 flex-col">
      <CustomCursor />
      <div className="min-h-0 flex-1">
        <Routes>
          <Route element={<Layout onNotify={push} />}>
            <Route index element={<ChatOutletAnchor />} />
            <Route path="/workspace" element={<Workspace toast={push} />} />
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
            <Route path="/logo-preview" element={<LogoPreview />} />
            <Route path="/welcome" element={<Welcome />} />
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
        <Shell />
      </ChatSessionProvider>
    </AppStateProvider>
  );
}
