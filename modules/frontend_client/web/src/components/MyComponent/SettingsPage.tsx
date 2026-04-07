import { useEffect, useState } from "react";
import { checkHealth, getAgentStatus, getDatasources, getSystemParams, triggerCleanup, exportSettingsData } from "../../services/api";
import type { AgentStatusResponse } from "../../types/chat";
import "./SettingsPage.css";

export default function SettingsPage() {
  const [health, setHealth] = useState<{ ok: boolean; service: string; skills: number } | null>(null);
  const [agentStatus, setAgentStatus] = useState<AgentStatusResponse | null>(null);
  
  // Phase 6 Governance State
  const [datasources, setDatasources] = useState<any[]>([]);
  const [systemParams, setSystemParams] = useState<any>(null);
  const [cleanupResult, setCleanupResult] = useState<any>(null);
  const [exportResult, setExportResult] = useState<any>(null);
  const [daysToKeep, setDaysToKeep] = useState<number>(30);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    void checkHealth().then(setHealth).catch(() => setHealth(null));
    void getAgentStatus().then(setAgentStatus).catch(() => setAgentStatus(null));
    
    // Fetch Governance Data
    void getDatasources().then(res => setDatasources(res.datasources || [])).catch(console.error);
    void getSystemParams().then(res => setSystemParams(res)).catch(console.error);
  }, []);

  const handleCleanup = async () => {
    setLoading(true);
    setCleanupResult(null);
    try {
      const res = await triggerCleanup(daysToKeep);
      setCleanupResult({ success: true, data: res });
    } catch (err) {
      setCleanupResult({ success: false, error: String(err) });
    } finally {
      setLoading(false);
    }
  };

  const handleExport = async () => {
    setLoading(true);
    setExportResult(null);
    try {
      const res = await exportSettingsData("runs");
      setExportResult({ success: true, data: res });
    } catch (err) {
      setExportResult({ success: false, error: String(err) });
    } finally {
      setLoading(false);
    }
  };

  const getStatusClass = (status: string) => {
    if (status === 'connected' || status === 'ok' || status === 'running') return 'success';
    if (status === 'error' || status === 'failed') return 'error';
    return 'muted';
  };

  return (
    <div className="settings-page-container">
      <div className="settings-header">
        <h2>配置 (治理与设置)</h2>
        <p>展示当前系统运行参数、数据源状态及全局清理与导出能力。</p>
      </div>

      <div className="settings-content">
        <div className="settings-column">
          {/* Datasources */}
          <section className="settings-section">
            <div className="settings-section-header">
              <h3>数据源状态</h3>
              <span>管理已连接的数据源及其健康状态</span>
            </div>
            <div className="settings-section-body">
              {datasources.length === 0 ? (
                <div className="settings-empty">暂无数据源</div>
              ) : (
                <ul className="settings-list">
                  {datasources.map((ds, idx) => (
                    <li key={idx} className="settings-list-item">
                      <div className="settings-item-main">
                        <span className="settings-item-title">{ds.name}</span>
                        <span className="settings-item-meta">{ds.description}</span>
                      </div>
                      <span className={`status-pill ${getStatusClass(ds.status)}`}>
                        {ds.status}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </section>

          {/* System Params */}
          <section className="settings-section">
            <div className="settings-section-header">
              <h3>系统参数</h3>
              <span>系统底层配置与运行环境信息</span>
            </div>
            <div className="settings-section-body">
              <div className="settings-detail-card">
                <div className="detail-card-row">
                  <span className="detail-label">Version</span>
                  <span className="detail-value">{systemParams?.version ?? "-"}</span>
                </div>
                <div className="detail-card-row">
                  <span className="detail-label">Sandbox Type</span>
                  <span className="detail-value">{systemParams?.sandbox_type ?? "-"}</span>
                </div>
                <div className="detail-card-row">
                  <span className="detail-label">DB Path</span>
                  <span className="detail-value font-mono">{systemParams?.db_path ?? "-"}</span>
                </div>
                <div className="detail-card-row">
                  <span className="detail-label">API Service</span>
                  <span className="detail-value">{health?.service ?? "未知"}</span>
                </div>
                <div className="detail-card-row">
                  <span className="detail-label">Loaded Skills</span>
                  <span className="detail-value">{health?.skills ?? "-"}</span>
                </div>
              </div>
            </div>
          </section>
        </div>

        <div className="settings-column">
          {/* Governance: Cleanup */}
          <section className="settings-section">
            <div className="settings-section-header">
              <h3>数据清理</h3>
              <span>清理过期的运行记录、事件与系统日志</span>
            </div>
            <div className="settings-section-body">
              <div className="settings-action-row">
                <div className="settings-input-group">
                  <label>保留天数</label>
                  <input 
                    type="number" 
                    value={daysToKeep} 
                    onChange={(e) => setDaysToKeep(Number(e.target.value))}
                    className="settings-input"
                    min="1"
                  />
                </div>
                <button 
                  className="settings-btn btn-danger" 
                  onClick={handleCleanup} 
                  disabled={loading}
                >
                  {loading ? "执行中..." : "执行清理"}
                </button>
              </div>
              
              {cleanupResult && (
                <div className={`settings-feedback ${cleanupResult.success ? 'success' : 'error'}`}>
                  {!cleanupResult.success ? (
                    <div className="feedback-error">{cleanupResult.error}</div>
                  ) : (
                    <div className="feedback-success">
                      <div className="feedback-title">{cleanupResult.data.message || "清理成功"}</div>
                      <div className="feedback-stats">
                        <div className="stat-item">
                          <span className="stat-label">Runs</span>
                          <span className="stat-value">{cleanupResult.data.deleted_runs}</span>
                        </div>
                        <div className="stat-item">
                          <span className="stat-label">Events</span>
                          <span className="stat-value">{cleanupResult.data.deleted_events}</span>
                        </div>
                        <div className="stat-item">
                          <span className="stat-label">Checkpoints</span>
                          <span className="stat-value">{cleanupResult.data.deleted_checkpoints}</span>
                        </div>
                        <div className="stat-item">
                          <span className="stat-label">Agent Runs</span>
                          <span className="stat-value">{cleanupResult.data.deleted_agent_runs}</span>
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          </section>

          {/* Governance: Export */}
          <section className="settings-section">
            <div className="settings-section-header">
              <h3>数据导出</h3>
              <span>导出系统运行数据用于备份或分析</span>
            </div>
            <div className="settings-section-body">
              <div className="settings-action-row">
                <span className="settings-meta-text">将导出系统最近的 Runs 记录</span>
                <button 
                  className="settings-btn btn-primary" 
                  onClick={handleExport} 
                  disabled={loading}
                >
                  {loading ? "导出中..." : "导出最近 Runs"}
                </button>
              </div>

              {exportResult && (
                <div className={`settings-feedback ${exportResult.success ? 'success' : 'error'}`}>
                  {!exportResult.success ? (
                    <div className="feedback-error">{exportResult.error}</div>
                  ) : (
                    <div className="feedback-success">
                      <div className="feedback-title">导出成功</div>
                      <p className="feedback-desc">成功导出 {exportResult.data.exported_data?.length || 0} 条记录。完整 payload 已输出至控制台。</p>
                    </div>
                  )}
                </div>
              )}
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
