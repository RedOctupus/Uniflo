import { useEffect, useState } from "react";
import { getRuns, getRunDetail } from "../../services/api";
import "./TrackingAuditPage.css";

export default function TrackingAuditPage() {
  const [runs, setRuns] = useState<any[]>([]);
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [runDetail, setRunDetail] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [expandedEvents, setExpandedEvents] = useState<Record<number, boolean>>({});

  useEffect(() => {
    fetchRuns().then(() => {
      // Check if there is a run_id in URL
      const urlParams = new URLSearchParams(window.location.search);
      const runIdFromUrl = urlParams.get('run_id');
      if (runIdFromUrl) {
        setSelectedRunId(runIdFromUrl);
      }
    });
  }, []);

  useEffect(() => {
    if (selectedRunId) {
      fetchRunDetail(selectedRunId);
      setExpandedEvents({});
    } else {
      setRunDetail(null);
    }
  }, [selectedRunId]);

  const fetchRuns = async () => {
    try {
      const data = await getRuns(50, 0);
      setRuns(data);
    } catch (err) {
      console.error("Failed to fetch runs", err);
    }
  };

  const fetchRunDetail = async (runId: string) => {
    setLoading(true);
    try {
      const data = await getRunDetail(runId);
      setRunDetail(data);
    } catch (err) {
      console.error("Failed to fetch run detail", err);
    } finally {
      setLoading(false);
    }
  };

  const toggleEvent = (idx: number) => {
    setExpandedEvents(prev => ({ ...prev, [idx]: !prev[idx] }));
  };

  const renderPayload = (payload: any) => {
    if (!payload) return <span className="text-muted">无附加数据</span>;
    
    // Extract readable parts
    const { content, tool_calls, error, agent_role, ...rest } = payload;
    
    return (
      <div className="payload-container" style={{ fontSize: '13px', background: '#f8fafc', padding: '12px', borderRadius: '8px', border: '1px solid #e2e8f0', marginTop: '8px' }}>
        {agent_role && <div style={{ marginBottom: '6px' }}><span style={{ fontWeight: 600, color: '#475569' }}>执行角色:</span> <span className="font-mono text-primary">{agent_role}</span></div>}
        
        {content && (
          <div style={{ marginBottom: '8px' }}>
            <span style={{ fontWeight: 600, color: '#475569', display: 'block', marginBottom: '4px' }}>内容输出:</span>
            <div style={{ background: 'white', padding: '8px', borderRadius: '4px', border: '1px solid #e2e8f0', whiteSpace: 'pre-wrap', wordBreak: 'break-word' }}>
              {typeof content === 'string' ? content : JSON.stringify(content)}
            </div>
          </div>
        )}

        {tool_calls && tool_calls.length > 0 && (
          <div style={{ marginBottom: '8px' }}>
            <span style={{ fontWeight: 600, color: '#475569', display: 'block', marginBottom: '4px' }}>工具调用:</span>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
              {tool_calls.map((tc: any, i: number) => (
                <div key={i} style={{ background: 'white', padding: '8px', borderRadius: '4px', border: '1px solid #e2e8f0' }}>
                  <div className="font-mono" style={{ color: '#0284c7', fontWeight: 500, marginBottom: '4px' }}>{tc.function?.name || 'Unknown'}</div>
                  <div className="font-mono" style={{ fontSize: '12px', color: '#64748b' }}>{tc.function?.arguments}</div>
                </div>
              ))}
            </div>
          </div>
        )}

        {error && (
          <div style={{ marginBottom: '8px' }}>
            <span style={{ fontWeight: 600, color: '#ef4444', display: 'block', marginBottom: '4px' }}>错误信息:</span>
            <div style={{ background: '#fef2f2', padding: '8px', borderRadius: '4px', border: '1px solid #fca5a5', color: '#b91c1c' }}>
              {typeof error === 'string' ? error : JSON.stringify(error)}
            </div>
          </div>
        )}

        {Object.keys(rest).length > 0 && (
          <details style={{ marginTop: '8px' }}>
            <summary style={{ cursor: 'pointer', color: '#64748b', userSelect: 'none', outline: 'none' }}>查看完整元数据 (Raw JSON)</summary>
            <pre style={{ marginTop: '8px', padding: '8px', background: '#1e293b', color: '#e2e8f0', borderRadius: '4px', overflowX: 'auto', fontSize: '12px' }}>
              {JSON.stringify(rest, null, 2)}
            </pre>
          </details>
        )}
      </div>
    );
  };

  return (
    <div className="page-container">
      <div className="page-header">
        <h2>轨迹与审计</h2>
        <p>基于 Run-centric 视角的真实执行历史、状态流转与完整快照。</p>
      </div>

      <div className="page-content audit-content">
        {/* Left Column: Trace List */}
        <div className="audit-list-section">
          <div className="audit-section-header" style={{ marginBottom: '16px' }}>
            <h3>轨迹列表</h3>
            <span>选择任务轨迹查看调用详情</span>
          </div>

          <div className="audit-list" style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            {runs.length === 0 ? (
              <div className="empty-state">暂无运行记录</div>
            ) : (
              runs.map((r) => {
                const isActive = selectedRunId === r.run_id;
                const tone = r.status === 'completed' ? 'success' : r.status === 'running' ? 'warning' : r.status === 'failed' ? 'error' : 'muted';
                const displayStatus = r.status === 'completed' ? '已完成' : r.status === 'running' ? '运行中' : r.status === 'failed' ? '失败' : r.status;
                const source = r.source_job_id ? `Job (${r.source_job_id.substring(0,8)})` : r.second_level_skill_id ? `Skill (${r.second_level_skill_id.substring(0,8)})` : "Direct API";

                return (
                  <button
                    key={r.run_id}
                    className={`audit-list-item ${isActive ? 'active' : ''}`}
                    onClick={() => setSelectedRunId(r.run_id)}
                    style={{ textAlign: 'left', padding: '12px', border: '1px solid', borderColor: isActive ? '#3b82f6' : '#e2e8f0', borderRadius: '8px', background: isActive ? '#eff6ff' : 'white', cursor: 'pointer', transition: 'all 0.2s' }}
                  >
                    <div className="audit-item-header" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px' }}>
                      <div className="audit-item-title font-mono" style={{ fontWeight: 600, color: isActive ? '#1d4ed8' : '#0f172a' }}>{r.run_id.substring(0, 12)}...</div>
                      <div className={`status-pill ${tone}`} style={{ fontSize: '11px', padding: '2px 6px' }}>{displayStatus}</div>
                    </div>
                    <div className="audit-item-meta" style={{ fontSize: '12px', color: '#64748b', marginBottom: '4px' }}>
                      {r.updated_at ? new Date(r.updated_at).toLocaleString() : "未知时间"}
                    </div>
                    <div className="audit-item-sub" style={{ fontSize: '12px', color: '#475569' }}>
                      <span style={{ fontWeight: 500 }}>{r.entry_type}</span> · {source}
                    </div>
                  </button>
                );
              })
            )}
          </div>
        </div>

        {/* Right Column: Trace Details */}
        <div className="audit-detail-section">
          <div className="audit-section-header" style={{ marginBottom: '16px' }}>
            <h3>轨迹详情</h3>
            <span>查看系统执行流程、AgentRuns、Checkpoints 和能力调用</span>
          </div>

          {!selectedRunId ? (
            <div className="empty-state" style={{ height: '100%', borderRadius: 0, border: 'none' }}>请在左侧选择一个轨迹查看详情</div>
          ) : loading ? (
            <div className="empty-state" style={{ height: '100%', borderRadius: 0, border: 'none' }}>加载中...</div>
          ) : runDetail && runDetail.ok ? (
            <div className="audit-detail-content" style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
              {/* Basic Info Card */}
              <div className="audit-info-card" style={{ background: 'white', padding: '20px', borderRadius: '12px', border: '1px solid #e2e8f0' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px', borderBottom: '1px solid #f1f5f9', paddingBottom: '12px' }}>
                  <h4 style={{ margin: 0, fontSize: '16px', fontWeight: 600 }}>基本信息</h4>
                  <span className={`status-pill ${runDetail.run.status === 'completed' ? 'success' : runDetail.run.status === 'running' ? 'warning' : runDetail.run.status === 'failed' ? 'error' : 'muted'}`}>
                    {runDetail.run.status}
                  </span>
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '16px' }}>
                  <div className="info-row" style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
                    <span className="info-label" style={{ fontSize: '12px', color: '#64748b' }}>Run ID</span>
                    <span className="info-value font-mono text-primary">{runDetail.run.run_id}</span>
                  </div>
                  <div className="info-row" style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
                    <span className="info-label" style={{ fontSize: '12px', color: '#64748b' }}>入口类型 (Entry Type)</span>
                    <span className="info-value" style={{ fontWeight: 500 }}>{runDetail.run.entry_type}</span>
                  </div>
                  <div className="info-row" style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
                    <span className="info-label" style={{ fontSize: '12px', color: '#64748b' }}>当前阶段 (Stage)</span>
                    <span className="info-value">{runDetail.run.stage}</span>
                  </div>
                  <div className="info-row" style={{ display: 'flex', flexDirection: 'column', gap: '4px', gridColumn: '1 / -1' }}>
                    <span className="info-label" style={{ fontSize: '12px', color: '#64748b' }}>目标 (Goal)</span>
                    <span className="info-value" style={{ background: '#f8fafc', padding: '8px', borderRadius: '4px', border: '1px solid #f1f5f9' }}>{runDetail.run.goal || "无"}</span>
                  </div>
                </div>
              </div>

              {/* Capability Summary Card */}
              <div className="audit-summary-card" style={{ background: 'white', padding: '20px', borderRadius: '12px', border: '1px solid #e2e8f0' }}>
                <h4 className="summary-title" style={{ margin: '0 0 16px 0', fontSize: '16px', fontWeight: 600 }}>能力调用摘要</h4>
                <div className="summary-grid" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '16px' }}>
                  <div className="summary-item">
                    <div className="summary-label" style={{ fontSize: '12px', color: '#64748b', marginBottom: '4px' }}>Skills</div>
                    <div className="summary-value" style={{ fontWeight: 500 }}>{runDetail.skill_summary?.length ? runDetail.skill_summary.join(", ") : "无"}</div>
                  </div>
                  <div className="summary-item">
                    <div className="summary-label" style={{ fontSize: '12px', color: '#64748b', marginBottom: '4px' }}>Tools</div>
                    <div className="summary-value" style={{ fontWeight: 500 }}>{runDetail.tool_summary?.length ? runDetail.tool_summary.join(", ") : "无"}</div>
                  </div>
                  <div className="summary-item">
                    <div className="summary-label" style={{ fontSize: '12px', color: '#64748b', marginBottom: '4px' }}>MCPs</div>
                    <div className="summary-value" style={{ fontWeight: 500 }}>{runDetail.mcp_summary?.length ? runDetail.mcp_summary.join(", ") : "无"}</div>
                  </div>
                  <div className="summary-item">
                    <div className="summary-label" style={{ fontSize: '12px', color: '#64748b', marginBottom: '4px' }}>Data Ingest</div>
                    <div className="summary-value" style={{ fontWeight: 500 }}>{runDetail.data_ingest_summary?.length ? runDetail.data_ingest_summary.join(", ") : "无"}</div>
                  </div>
                </div>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '24px' }}>
                {/* Agent Runs */}
                <div className="tracking-block" style={{ background: 'white', padding: '20px', borderRadius: '12px', border: '1px solid #e2e8f0' }}>
                  <h4 className="tracking-title" style={{ margin: '0 0 16px 0', fontSize: '16px', fontWeight: 600 }}>执行代理 (Agent Runs)</h4>
                  {runDetail.agent_runs?.length > 0 ? (
                    <div className="agent-run-list" style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                      {runDetail.agent_runs.map((ar: any, idx: number) => (
                        <div key={idx} className="agent-run-item" style={{ padding: '12px', background: '#f8fafc', borderRadius: '8px', border: '1px solid #f1f5f9' }}>
                          <div className="agent-run-header" style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '8px' }}>
                            <span className="agent-role font-mono text-primary" style={{ fontWeight: 600 }}>{ar.agent_role}</span>
                            <span className={`status-pill ${ar.status === 'completed' ? 'success' : ar.status === 'running' ? 'warning' : 'muted'}`} style={{ fontSize: '11px' }}>{ar.status}</span>
                          </div>
                          <div className="agent-run-desc" style={{ fontSize: '13px', color: '#475569' }}>{ar.output_summary || ar.input_summary || "暂无描述"}</div>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div className="tracking-empty text-muted">无 Agent Runs</div>
                  )}
                </div>

                {/* Checkpoints */}
                <div className="tracking-block" style={{ background: 'white', padding: '20px', borderRadius: '12px', border: '1px solid #e2e8f0' }}>
                  <h4 className="tracking-title" style={{ margin: '0 0 16px 0', fontSize: '16px', fontWeight: 600 }}>状态快照 (Checkpoints)</h4>
                  {runDetail.checkpoints?.length > 0 ? (
                    <div className="checkpoint-list" style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                      {runDetail.checkpoints.map((c: any, idx: number) => (
                        <div key={idx} className="checkpoint-item" style={{ padding: '12px', background: '#f8fafc', borderRadius: '8px', border: '1px solid #f1f5f9' }}>
                          <div className="checkpoint-time" style={{ fontSize: '12px', color: '#64748b', marginBottom: '4px' }}>{new Date(c.created_at).toLocaleString()}</div>
                          <div className="checkpoint-stage" style={{ fontWeight: 500, color: '#0f172a' }}>Stage: {c.stage}</div>
                          <div className="checkpoint-id font-mono text-muted" style={{ fontSize: '11px', marginTop: '4px' }}>ID: {c.checkpoint_id.substring(0,12)}...</div>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div className="tracking-empty text-muted">无 Checkpoints</div>
                  )}
                </div>
              </div>

              {/* Event Timeline */}
              <div className="audit-events-section" style={{ background: 'white', padding: '20px', borderRadius: '12px', border: '1px solid #e2e8f0' }}>
                <h4 className="events-title" style={{ margin: '0 0 24px 0', fontSize: '16px', fontWeight: 600 }}>完整事件时间线 (Event Timeline)</h4>
                {runDetail.events?.length > 0 ? (
                  <div className="events-timeline" style={{ position: 'relative', paddingLeft: '24px', borderLeft: '2px solid #e2e8f0', marginLeft: '12px' }}>
                    {runDetail.events.map((e: any, idx: number) => {
                      const isExpanded = expandedEvents[idx];
                      
                      // Map event type to color
                      let eventColor = '#94a3b8'; // default gray
                      if (e.event_type.includes('start')) eventColor = '#3b82f6'; // blue
                      if (e.event_type.includes('complete')) eventColor = '#10b981'; // green
                      if (e.event_type.includes('error') || e.event_type.includes('fail')) eventColor = '#ef4444'; // red
                      if (e.event_type.includes('tool')) eventColor = '#8b5cf6'; // purple

                      return (
                        <div key={idx} className="event-item" style={{ position: 'relative', marginBottom: '24px' }}>
                          <div className="event-icon" style={{ position: 'absolute', left: '-33px', top: '0', width: '16px', height: '16px', borderRadius: '50%', background: eventColor, border: '4px solid white', boxShadow: '0 0 0 1px #e2e8f0' }}></div>
                          <div 
                            className={`event-content ${isExpanded ? 'expanded' : ''}`}
                            onClick={() => toggleEvent(idx)}
                            style={{ background: isExpanded ? '#f8fafc' : 'transparent', padding: isExpanded ? '12px' : '0', borderRadius: '8px', cursor: 'pointer', transition: 'all 0.2s', border: isExpanded ? '1px solid #e2e8f0' : '1px solid transparent' }}
                          >
                            <div className="event-header" style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                              <span className="event-type" style={{ fontWeight: 600, color: '#0f172a', fontSize: '14px' }}>{e.event_type}</span>
                              <span className="event-time" style={{ fontSize: '12px', color: '#94a3b8' }}>{new Date(e.created_at).toLocaleString()}</span>
                              {!isExpanded && <span style={{ fontSize: '12px', color: '#3b82f6', marginLeft: 'auto' }}>点击查看详情</span>}
                            </div>
                            {isExpanded && (
                              <div className="event-payload" style={{ marginTop: '12px', cursor: 'default' }} onClick={(ev) => ev.stopPropagation()}>
                                {renderPayload(e.payload)}
                              </div>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                ) : (
                  <div className="tracking-empty text-muted">暂无事件</div>
                )}
              </div>
              
            </div>
          ) : (
            <div className="empty-state" style={{ height: '100%', borderRadius: 0, border: 'none' }}>加载详情失败</div>
          )}
        </div>
      </div>
    </div>
  );
}
