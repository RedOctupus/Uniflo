import { useEffect, useState } from "react";
import { checkHealth, getAgentStatus } from "../../services/api";
import type { AgentStatusResponse } from "../../types/chat";
import "./SettingsPage.css";

export default function SettingsPage() {
  const [health, setHealth] = useState<{ ok: boolean; service: string; skills: number } | null>(null);
  const [agentStatus, setAgentStatus] = useState<AgentStatusResponse | null>(null);

  useEffect(() => {
    void checkHealth().then(setHealth).catch(() => setHealth(null));
    void getAgentStatus().then(setAgentStatus).catch(() => setAgentStatus(null));
  }, []);

  return (
    <div className="settings-content">
      <div className="settings-header">
        <h2>设置</h2>
        <span>展示当前 API 与 chat runtime 的实时状态。</span>
      </div>

      <div className="settings-grid">
        <section className="settings-card">
          <h3>后端服务</h3>
          <div className="settings-group">
            <div className="settings-row-light">
              <span>service</span>
              <span>{health?.service ?? "未知"}</span>
            </div>
            <div className="settings-row-light">
              <span>skills</span>
              <span>{health?.skills ?? "-"}</span>
            </div>
          </div>
        </section>

        <section className="settings-card">
          <h3>Chat Runtime</h3>
          <div className="settings-group">
            <div className="settings-row-light">
              <span>status</span>
              <span>{agentStatus?.status ?? "未知"}</span>
            </div>
            <div className="settings-row-light">
              <span>agent_initialized</span>
              <span>{String(agentStatus?.agent_initialized ?? false)}</span>
            </div>
            <div className="settings-row-light">
              <span>error</span>
              <span>{agentStatus?.error ?? "-"}</span>
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
