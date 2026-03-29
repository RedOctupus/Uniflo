import { useEffect, useState } from "react";
import { getAgentStatus, getApiHealth } from "../../services/api";
import type { AgentStatusResponse, ApiHealthResponse } from "../../types/chat";
import BackendRunPage from "./BackendRunPage";
import DialogPage from "./DialogPage";
import MarketPage from "./MarketPage";
import SettingsPage from "./SettingsPage";
import Sidebar from "./Sidebar";
import TrackingAuditPage from "./TrackingAuditPage";
import WorkflowSkillsPage from "./WorkflowSkillsPage";
import "./ChatPage.css";

export default function ChatPage() {
  const [activeTab, setActiveTab] = useState("对话");
  const [health, setHealth] = useState<ApiHealthResponse | null>(null);
  const [agentStatus, setAgentStatus] = useState<AgentStatusResponse | null>(null);

  useEffect(() => {
    void getApiHealth().then(setHealth).catch(() => setHealth(null));
    void getAgentStatus().then(setAgentStatus).catch(() => setAgentStatus(null));
  }, []);

  function renderMainContent() {
    if (activeTab === "对话") return <DialogPage />;
    if (activeTab === "市场") return <MarketPage />;
    if (activeTab === "工作流与 Skills") return <WorkflowSkillsPage />;
    if (activeTab === "后台运行") return <BackendRunPage />;
    if (activeTab === "轨迹与审计") return <TrackingAuditPage />;
    if (activeTab === "设置") return <SettingsPage />;
    return null;
  }

  return (
    <div className="chat-page-container">
      <Sidebar
        activeTab={activeTab}
        onTabChange={setActiveTab}
        agentReady={Boolean(health?.agent_initialized ?? agentStatus?.agent_initialized)}
      />
      <main className="chat-main">
        <div className="chat-shell-header">
          <div>
            <h1>OpenUniflo Frontend</h1>
            <p>当前默认前端已切换为 `feature/FBR-v1` 整体 UI，并对齐当前 `/api/chat` 与 `/workflow/*`。</p>
          </div>
          <div className="chat-shell-meta">
            <span>runtime: {agentStatus?.status ?? "unknown"}</span>
            <span>agent_initialized: {String(agentStatus?.agent_initialized ?? false)}</span>
          </div>
        </div>
        <div className="chat-content">{renderMainContent()}</div>
      </main>
    </div>
  );
}
