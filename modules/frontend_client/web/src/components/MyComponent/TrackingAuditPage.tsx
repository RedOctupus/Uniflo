import { useEffect, useState } from "react";
import { getRuns, getRunDetail } from "../../services/api";
import "./TrackingAuditPage.css";

export default function TrackingAuditPage() {
  const [runs, setRuns] = useState<any[]>([]);
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [runDetail, setRunDetail] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [selectedEventIndex, setSelectedEventIndex] = useState<number | null>(null);

  useEffect(() => {
    fetchRuns();
  }, []);

  useEffect(() => {
    if (selectedRunId) {
      fetchRunDetail(selectedRunId);
      setSelectedEventIndex(null);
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

  return (
    <div className="page-container">
      <div className="page-header">
        <h2>轨迹与审计</h2>
        <p>基于 Run-centric 视角的真实执行历史、状态流转与完整快照。</p>
      </div>

      <div className="page-content audit-content">
        {/* Left Column: Trace List */}
        <div className="audit-list-section">
          <div className="audit-section-header">
            <h3>轨迹列表</h3>
            <span>选择任务轨迹查看调用详情</span>
          </div>

          <div className="audit-list">
            {runs.length === 0 ? (
              <div className="empty-state">暂无运行记录</div>
            ) : (
              runs.map((r) => {
                const isActive = selectedRunId === r.run_id;
                const tone = r.status === 'completed' ? 'success' : r.status === 'running' ? 'warning' : r.status === 'failed' ? 'error' : 'muted';
                const displayStatus = r.status === 'completed' ? '已完成' : r.status === 'running' ? '运行中' : r.status === 'failed' ? '失败' : r.status;
                const source = r.source_job_id ? `Job (${r.source_job_id})` : r.second_level_skill_id ? `Skill (${r.second_level_skill_id})` : "Direct API";

                return (
                  <button
                    key={r.run_id}
                    className={`audit-list-item ${isActive ? 'active' : ''}`}
                    onClick={() => setSelectedRunId(r.run_id)}
                  >
                    <div className="audit-item-header">
                      <div className="audit-item-title">{r.run_id}</div>
                      <div className={`status-pill ${tone}`}>{displayStatus}</div>
                    </div>
                    <div className="audit-item-meta">
                      {r.updated_at ? new Date(r.updated_at).toLocaleString() : "未知时间"}
                    </div>
                    <div className="audit-item-sub">
                      {r.goal || r.entry_type} · {source}
                    </div>
                  </button>
                );
              })
            )}
          </div>
        </div>

        {/* Right Column: Trace Details */}
        <div className="audit-detail-section">
          <div className="audit-section-header">
            <h3>轨迹详情</h3>
            <span>查看系统执行流程、AgentRuns、Checkpoints 和能力调用</span>
          </div>

          {!selectedRunId ? (
            <div className="empty-state" style={{ height: '100%', borderRadius: 0, border: 'none' }}>请在左侧选择一个轨迹查看详情</div>
          ) : loading ? (
            <div className="empty-state" style={{ height: '100%', borderRadius: 0, border: 'none' }}>加载中...</div>
          ) : runDetail && runDetail.ok ? (
            <div className="audit-detail-content">
              {/* Basic Info Card */}
              <div className="audit-info-card">
                <div className="info-row">
                  <span className="info-label">Run ID</span>
                  <span className="info-value">{runDetail.run.run_id}</span>
                </div>
                <div className="info-row">
                  <span className="info-label">Entry Type</span>
                  <span className="info-value">{runDetail.run.entry_type}</span>
                </div>
                <div className="info-row">
                  <span className="info-label">Goal</span>
                  <span className="info-value">{runDetail.run.goal || "无"}</span>
                </div>
                <div className="info-row">
                  <span className="info-label">Stage</span>
                  <span className="info-value">{runDetail.run.stage}</span>
                </div>
              </div>

              {/* Capability Summary Card */}
              <div className="audit-summary-card">
                <h4 className="summary-title">能力调用摘要</h4>
                <div className="summary-grid">
                  <div className="summary-item">
                    <div className="summary-label">Skills</div>
                    <div className="summary-value">{runDetail.skill_summary?.length ? runDetail.skill_summary.join(", ") : "无"}</div>
                  </div>
                  <div className="summary-item">
                    <div className="summary-label">Tools</div>
                    <div className="summary-value">{runDetail.tool_summary?.length ? runDetail.tool_summary.join(", ") : "无"}</div>
                  </div>
                  <div className="summary-item">
                    <div className="summary-label">MCPs</div>
                    <div className="summary-value">{runDetail.mcp_summary?.length ? runDetail.mcp_summary.join(", ") : "无"}</div>
                  </div>
                  <div className="summary-item">
                    <div className="summary-label">Data Ingest</div>
                    <div className="summary-value">{runDetail.data_ingest_summary?.length ? runDetail.data_ingest_summary.join(", ") : "无"}</div>
                  </div>
                </div>
              </div>

              {/* Advanced Tracking (AgentRuns & Checkpoints) */}
              <div className="audit-advanced-tracking">
                {/* Agent Runs */}
                <div className="tracking-block">
                  <h4 className="tracking-title">Agent Runs</h4>
                  {runDetail.agent_runs?.length > 0 ? (
                    <div className="agent-run-list">
                      {runDetail.agent_runs.map((ar: any, idx: number) => (
                        <div key={idx} className="agent-run-item">
                          <div className="agent-run-header">
                            <span className="agent-role">{ar.agent_role}</span>
                            <span className={`status-pill ${ar.status === 'completed' ? 'success' : ar.status === 'running' ? 'warning' : 'muted'}`}>{ar.status}</span>
                          </div>
                          <div className="agent-run-desc">{ar.output_summary || ar.input_summary || "暂无描述"}</div>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div className="tracking-empty">无 Agent Runs</div>
                  )}
                </div>

                {/* Checkpoints */}
                <div className="tracking-block">
                  <h4 className="tracking-title">Checkpoints</h4>
                  {runDetail.checkpoints?.length > 0 ? (
                    <div className="checkpoint-list">
                      {runDetail.checkpoints.map((c: any, idx: number) => (
                        <div key={idx} className="checkpoint-item">
                          <div className="checkpoint-time">{new Date(c.created_at).toLocaleString()}</div>
                          <div className="checkpoint-stage">Stage: {c.stage}</div>
                          <div className="checkpoint-id">ID: {c.checkpoint_id}</div>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div className="tracking-empty">无 Checkpoints</div>
                  )}
                </div>
              </div>

              {/* Artifacts */}
              {runDetail.artifact_refs?.length > 0 && (
                <div className="audit-artifacts">
                  <h4 className="artifacts-title">Artifacts</h4>
                  <div className="artifacts-list">
                    {runDetail.artifact_refs.map((ref: string, idx: number) => (
                      <div key={idx} className="artifact-tag">{ref}</div>
                    ))}
                  </div>
                </div>
              )}

              {/* Event Timeline */}
              <div className="audit-events-section">
                <h4 className="events-title">关键事件流 (Events)</h4>
                {runDetail.events?.length > 0 ? (
                  <div className="events-timeline">
                    {runDetail.events.map((e: any, idx: number) => {
                      const isExpanded = selectedEventIndex === idx;
                      return (
                        <div key={idx} className="event-item">
                          <div className="event-icon">
                            {idx + 1 < 10 ? `0${idx + 1}` : idx + 1}
                          </div>
                          <div 
                            className={`event-content ${isExpanded ? 'expanded' : ''}`}
                            onClick={() => setSelectedEventIndex(isExpanded ? null : idx)}
                          >
                            <div className="event-header">
                              <span className="event-type">{e.event_type}</span>
                              <span className="event-time">{new Date(e.created_at).toLocaleString()}</span>
                            </div>
                            {isExpanded && (
                              <div className="event-payload">
                                <pre>{JSON.stringify(e.payload, null, 2)}</pre>
                              </div>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                ) : (
                  <div className="tracking-empty">暂无事件</div>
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
