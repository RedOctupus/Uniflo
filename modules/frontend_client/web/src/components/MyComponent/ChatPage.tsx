import { useEffect, useState } from "react";
import { getAgentStatus, getApiHealth } from "../../services/api";
import type { AgentStatusResponse, ApiHealthResponse } from "../../types/chat";
import BackendRunPage from "./BackendRunPage";
import DialogPage from "./DialogPage";
import MarketPage from "./MarketPage";
import SettingsPage from "./SettingsPage";
import Sidebar from "./Sidebar";
import TrackingAuditPage from "./TrackingAuditPage";
import LibraryPage from "./LibraryPage";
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
    if (activeTab === "市场") return <MarketPage />;
    if (activeTab === "对话") return <DialogPage />;
    if (activeTab === "我的应用与技能") return <LibraryPage />;
    if (activeTab === "后台运行") return <BackendRunPage />;
    if (activeTab === "轨迹与审计") return <TrackingAuditPage />;
    if (activeTab === "配置") return <SettingsPage />;
    return <DialogPage />;
  }

  function getTabSubtitle() {
    switch (activeTab) {
      case "市场": return "浏览系统预设与市场发布能力。";
      case "对话": return "与 Agent 交互，探索能力并沉淀资产。";
      case "我的应用与技能": return "管理您的二级 Skill (应用) 与一级原子能力资产。";
      case "后台运行": return "查看和管理正在后台执行的任务。";
      case "轨迹与审计": return "查看基于 Run 视角的完整执行轨迹。";
      case "配置": return "系统治理与基础配置。";
      default: return "前端 UI 展示";
    }
  }

  return (
    <div className="chat-page-container">
      <Sidebar />
      <main className="chat-main">
        <div className="chat-shell-header">
          <div>
            <h1>{activeTab}</h1>
            <p>{getTabSubtitle()}</p>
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
