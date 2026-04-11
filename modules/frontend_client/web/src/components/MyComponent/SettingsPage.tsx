import { useEffect, useState } from "react";
import { checkHealth, getAgentStatus, getDatasources, getSystemParams, triggerCleanup, exportSettingsData } from "../../services/api";
import type { AgentStatusResponse } from "../../types/chat";
import { useFeedback } from "./FeedbackContext";
import "./SettingsPage.css";

export default function SettingsPage() {
  const [health, setHealth] = useState<{ ok: boolean; service: string; skills: number } | null>(null);
  const [agentStatus, setAgentStatus] = useState<AgentStatusResponse | null>(null);
  
  // Phase 6 Governance State
  const [datasources, setDatasources] = useState<any[]>([]);
  const [systemParams, setSystemParams] = useState<any>(null);
  const [cleanupResult, setCleanupResult] = useState<any>(null);
  const [daysToKeep, setDaysToKeep] = useState<number>(30);
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState(false);

  const [managingDatasource, setManagingDatasource] = useState<any | null>(null);

  const { showToast } = useFeedback();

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
      showToast("数据清理成功", "success");
    } catch (err) {
      setCleanupResult({ success: false, error: String(err) });
      showToast("数据清理失败", "error");
    } finally {
      setLoading(false);
    }
  };

  const handleExport = async () => {
    setExporting(true);
    try {
      const res = await exportSettingsData("runs");
      const dataStr = JSON.stringify(res.exported_data || res, null, 2);
      const blob = new Blob([dataStr], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `uniflo_export_${new Date().toISOString().replace(/[:.]/g, "-")}.json`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
      showToast("导出成功并开始下载", "success");
    } catch (err) {
      showToast("导出失败: " + String(err), "error");
    } finally {
      setExporting(false);
    }
  };

  const handleManageDatasource = (ds: any) => {
    setManagingDatasource(ds);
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

      <div className="settings-content" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '24px' }}>
        <div className="settings-column" style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
          {/* Datasources */}
          <section className="settings-section" style={{ background: 'white', padding: '24px', borderRadius: '12px', border: '1px solid #e2e8f0' }}>
            <div className="settings-section-header" style={{ marginBottom: '16px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div>
                <h3 style={{ margin: '0 0 4px 0', fontSize: '16px', fontWeight: 600 }}>数据源状态</h3>
                <span style={{ fontSize: '13px', color: '#64748b' }}>管理已连接的数据源及其健康状态</span>
              </div>
            </div>
            <div className="settings-section-body">
              {datasources.length === 0 ? (
                <div className="settings-empty text-muted">暂无数据源</div>
              ) : (
                <ul className="settings-list" style={{ listStyle: 'none', padding: 0, margin: 0, display: 'flex', flexDirection: 'column', gap: '12px' }}>
                  {datasources.map((ds, idx) => (
                    <li key={idx} className="settings-list-item" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '12px', background: '#f8fafc', borderRadius: '8px', border: '1px solid #f1f5f9' }}>
                      <div className="settings-item-main" style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
                        <span className="settings-item-title" style={{ fontWeight: 500, color: '#0f172a' }}>{ds.name}</span>
                        <span className="settings-item-meta" style={{ fontSize: '12px', color: '#64748b' }}>{ds.description}</span>
                      </div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                        <span className={`status-pill ${getStatusClass(ds.status)}`} style={{ fontSize: '11px', padding: '2px 8px' }}>
                          {ds.status}
                        </span>
                        <button className="btn btn-secondary" style={{ fontSize: '12px', padding: '4px 8px' }} onClick={() => handleManageDatasource(ds)}>管理</button>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </section>

          {/* System Params */}
          <section className="settings-section" style={{ background: 'white', padding: '24px', borderRadius: '12px', border: '1px solid #e2e8f0' }}>
            <div className="settings-section-header" style={{ marginBottom: '16px' }}>
              <h3 style={{ margin: '0 0 4px 0', fontSize: '16px', fontWeight: 600 }}>系统参数</h3>
              <span style={{ fontSize: '13px', color: '#64748b' }}>系统底层配置与运行环境信息</span>
            </div>
            <div className="settings-section-body">
              <div className="settings-detail-card" style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                <div className="detail-card-row" style={{ display: 'flex', justifyContent: 'space-between', paddingBottom: '12px', borderBottom: '1px solid #f1f5f9' }}>
                  <div style={{ display: 'flex', flexDirection: 'column' }}>
                    <span className="detail-label" style={{ fontWeight: 500, color: '#475569' }}>版本 (Version)</span>
                    <span style={{ fontSize: '11px', color: '#94a3b8' }}>当前 Uniflo 系统版本号</span>
                  </div>
                  <span className="detail-value font-mono" style={{ color: '#0f172a' }}>{systemParams?.version ?? "-"}</span>
                </div>
                <div className="detail-card-row" style={{ display: 'flex', justifyContent: 'space-between', paddingBottom: '12px', borderBottom: '1px solid #f1f5f9' }}>
                  <div style={{ display: 'flex', flexDirection: 'column' }}>
                    <span className="detail-label" style={{ fontWeight: 500, color: '#475569' }}>沙箱环境 (Sandbox)</span>
                    <span style={{ fontSize: '11px', color: '#94a3b8' }}>代码执行的隔离策略</span>
                  </div>
                  <span className="detail-value" style={{ color: '#0f172a' }}>{systemParams?.sandbox_type ?? "-"}</span>
                </div>
                <div className="detail-card-row" style={{ display: 'flex', justifyContent: 'space-between', paddingBottom: '12px', borderBottom: '1px solid #f1f5f9' }}>
                  <div style={{ display: 'flex', flexDirection: 'column' }}>
                    <span className="detail-label" style={{ fontWeight: 500, color: '#475569' }}>数据库路径 (DB Path)</span>
                    <span style={{ fontSize: '11px', color: '#94a3b8' }}>本地 SQLite 数据库存储位置</span>
                  </div>
                  <span className="detail-value font-mono" style={{ color: '#0f172a', fontSize: '12px', maxWidth: '200px', wordBreak: 'break-all', textAlign: 'right' }}>{systemParams?.db_path ?? "-"}</span>
                </div>
                <div className="detail-card-row" style={{ display: 'flex', justifyContent: 'space-between', paddingBottom: '12px', borderBottom: '1px solid #f1f5f9' }}>
                  <div style={{ display: 'flex', flexDirection: 'column' }}>
                    <span className="detail-label" style={{ fontWeight: 500, color: '#475569' }}>API 服务 (API Service)</span>
                    <span style={{ fontSize: '11px', color: '#94a3b8' }}>核心后端的健康状态</span>
                  </div>
                  <span className={`status-pill ${health?.service === 'ok' ? 'success' : 'error'}`}>{health?.service ?? "未知"}</span>
                </div>
                <div className="detail-card-row" style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <div style={{ display: 'flex', flexDirection: 'column' }}>
                    <span className="detail-label" style={{ fontWeight: 500, color: '#475569' }}>已加载技能 (Loaded Skills)</span>
                    <span style={{ fontSize: '11px', color: '#94a3b8' }}>系统当前可用的基础技能数量</span>
                  </div>
                  <span className="detail-value font-mono" style={{ color: '#0f172a' }}>{health?.skills ?? "-"}</span>
                </div>
              </div>
            </div>
          </section>
        </div>

        <div className="settings-column" style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
          {/* Governance: Cleanup */}
          <section className="settings-section" style={{ background: 'white', padding: '24px', borderRadius: '12px', border: '1px solid #e2e8f0' }}>
            <div className="settings-section-header" style={{ marginBottom: '16px' }}>
              <h3 style={{ margin: '0 0 4px 0', fontSize: '16px', fontWeight: 600 }}>数据清理</h3>
              <span style={{ fontSize: '13px', color: '#64748b' }}>定期清理过期的运行记录、事件与系统日志，释放存储空间。</span>
            </div>
            <div className="settings-section-body">
              <div className="settings-action-row" style={{ display: 'flex', alignItems: 'flex-end', gap: '16px', marginBottom: '16px', padding: '16px', background: '#f8fafc', borderRadius: '8px', border: '1px solid #e2e8f0' }}>
                <div className="settings-input-group" style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: '8px' }}>
                  <label style={{ fontSize: '13px', fontWeight: 500, color: '#475569' }}>保留最近 N 天的数据</label>
                  <input 
                    type="number" 
                    value={daysToKeep} 
                    onChange={(e) => setDaysToKeep(Number(e.target.value))}
                    className="settings-input"
                    style={{ padding: '8px 12px', border: '1px solid #cbd5e1', borderRadius: '6px', outline: 'none' }}
                    min="1"
                  />
                </div>
                <button 
                  className="btn btn-danger" 
                  onClick={handleCleanup} 
                  disabled={loading}
                  style={{ padding: '8px 16px', height: '38px' }}
                >
                  {loading ? "执行中..." : "立即清理"}
                </button>
              </div>
              
              {cleanupResult && (
                <div className={`settings-feedback ${cleanupResult.success ? 'success' : 'error'}`} style={{ padding: '16px', borderRadius: '8px', background: cleanupResult.success ? '#ecfdf5' : '#fef2f2', border: `1px solid ${cleanupResult.success ? '#a7f3d0' : '#fecaca'}`, color: cleanupResult.success ? '#065f46' : '#991b1b' }}>
                  {!cleanupResult.success ? (
                    <div className="feedback-error">{cleanupResult.error}</div>
                  ) : (
                    <div className="feedback-success">
                      <div className="feedback-title" style={{ fontWeight: 600, marginBottom: '12px' }}>{cleanupResult.data.message || "清理成功"}</div>
                      <div className="feedback-stats" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '8px' }}>
                        <div className="stat-item" style={{ display: 'flex', justifyContent: 'space-between', fontSize: '13px' }}>
                          <span className="stat-label">Runs</span>
                          <span className="stat-value font-mono font-bold">{cleanupResult.data.deleted_runs}</span>
                        </div>
                        <div className="stat-item" style={{ display: 'flex', justifyContent: 'space-between', fontSize: '13px' }}>
                          <span className="stat-label">Events</span>
                          <span className="stat-value font-mono font-bold">{cleanupResult.data.deleted_events}</span>
                        </div>
                        <div className="stat-item" style={{ display: 'flex', justifyContent: 'space-between', fontSize: '13px' }}>
                          <span className="stat-label">Checkpoints</span>
                          <span className="stat-value font-mono font-bold">{cleanupResult.data.deleted_checkpoints}</span>
                        </div>
                        <div className="stat-item" style={{ display: 'flex', justifyContent: 'space-between', fontSize: '13px' }}>
                          <span className="stat-label">Agent Runs</span>
                          <span className="stat-value font-mono font-bold">{cleanupResult.data.deleted_agent_runs}</span>
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          </section>

          {/* Governance: Export */}
          <section className="settings-section" style={{ background: 'white', padding: '24px', borderRadius: '12px', border: '1px solid #e2e8f0' }}>
            <div className="settings-section-header" style={{ marginBottom: '16px' }}>
              <h3 style={{ margin: '0 0 4px 0', fontSize: '16px', fontWeight: 600 }}>数据导出</h3>
              <span style={{ fontSize: '13px', color: '#64748b' }}>将系统核心运行数据（Runs、Jobs 等）导出为 JSON 文件，用于离线备份或高级分析。</span>
            </div>
            <div className="settings-section-body">
              <div className="settings-action-row" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '16px', background: '#f8fafc', borderRadius: '8px', border: '1px solid #e2e8f0' }}>
                <span className="settings-meta-text" style={{ fontSize: '13px', color: '#475569' }}>导出全部可见的 Runs 记录</span>
                <button 
                  className="btn btn-primary" 
                  onClick={handleExport} 
                  disabled={exporting}
                  style={{ padding: '8px 16px' }}
                >
                  {exporting ? "生成并下载中..." : "下载 JSON"}
                </button>
              </div>
            </div>
          </section>
        </div>
      </div>

      {managingDatasource && (
        <div className="modal-overlay" onClick={() => setManagingDatasource(null)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()} style={{ width: '500px', maxWidth: '90vw' }}>
            <div className="modal-header">
              <h3 className="modal-title">数据源详情 ({managingDatasource.name})</h3>
              <button className="btn-close" onClick={() => setManagingDatasource(null)}>&times;</button>
            </div>
            <div className="modal-body">
              <div className="detail-section" style={{ marginBottom: '16px' }}>
                <div className="detail-label" style={{ fontSize: '13px', color: '#64748b', marginBottom: '4px' }}>描述</div>
                <div className="detail-value" style={{ fontWeight: 500 }}>{managingDatasource.description || "无描述"}</div>
              </div>
              <div className="detail-section" style={{ marginBottom: '16px' }}>
                <div className="detail-label" style={{ fontSize: '13px', color: '#64748b', marginBottom: '4px' }}>当前状态</div>
                <div className="detail-value">
                  <span className={`status-pill ${getStatusClass(managingDatasource.status)}`}>{managingDatasource.status}</span>
                </div>
              </div>
              <div className="detail-section" style={{ marginBottom: '16px' }}>
                <div className="detail-label" style={{ fontSize: '13px', color: '#64748b', marginBottom: '4px' }}>配置来源</div>
                <div className="detail-value font-mono" style={{ background: '#f1f5f9', padding: '8px', borderRadius: '4px', fontSize: '12px' }}>
                  {managingDatasource.source_type || "环境变量 (Environment Variables)"}
                </div>
              </div>
              <div className="detail-section" style={{ marginBottom: '24px' }}>
                <div className="detail-label" style={{ fontSize: '13px', color: '#64748b', marginBottom: '4px' }}>可配置项</div>
                <div className="detail-value" style={{ fontSize: '13px', color: '#475569', lineHeight: '1.6' }}>
                  <p>出于安全考虑，敏感凭证配置（如 API Keys、数据库密码等）目前仅支持通过 <code>.env</code> 文件或宿主机环境变量进行修改。</p>
                  <p style={{ marginTop: '8px' }}>请联系系统管理员或前往服务器实例更新凭证，修改后重启 API 服务即可生效。</p>
                </div>
              </div>
              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '12px', borderTop: '1px solid #e2e8f0', paddingTop: '16px' }}>
                <button className="btn btn-secondary" onClick={() => {
                  setManagingDatasource(null);
                  showToast("正在刷新数据源状态...", "info");
                  getDatasources().then(res => {
                    setDatasources(res.datasources || []);
                    showToast("数据源状态已刷新", "success");
                  }).catch(() => showToast("刷新失败", "error"));
                }}>
                  刷新状态
                </button>
                <button className="btn btn-primary" onClick={() => setManagingDatasource(null)}>
                  完成
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
