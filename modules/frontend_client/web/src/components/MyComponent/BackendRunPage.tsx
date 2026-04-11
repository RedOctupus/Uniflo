import { useEffect, useState, useRef } from "react";
import { getBackgroundJobs, getBackgroundJobDetail, controlBackgroundJob } from "../../services/api";
import { useFeedback } from "./FeedbackContext";
import "./BackendRunPage.css";

export default function BackendRunPage() {
  const [jobs, setJobs] = useState<any[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<string | null>(null);
  const [jobDetail, setJobDetail] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const pollInterval = useRef<number | null>(null);
  const { showToast, showConfirm } = useFeedback();

  const [statusFilter, setStatusFilter] = useState<string>('all');

  const fetchJobs = async () => {
    try {
      const data = await getBackgroundJobs();
      setJobs(data);
    } catch (err) {
      console.error("Failed to fetch jobs", err);
    }
  };

  const fetchJobDetail = async (jobId: string) => {
    setLoading(true);
    try {
      const data = await getBackgroundJobDetail(jobId);
      setJobDetail(data);
    } catch (err) {
      console.error("Failed to fetch job detail", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchJobs();
    const interval = window.setInterval(fetchJobs, 10000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    if (selectedJobId) {
      fetchJobDetail(selectedJobId);
      if (pollInterval.current) clearInterval(pollInterval.current);
      pollInterval.current = window.setInterval(() => fetchJobDetail(selectedJobId), 5000);
    } else {
      setJobDetail(null);
      if (pollInterval.current) clearInterval(pollInterval.current);
    }
    return () => {
      if (pollInterval.current) clearInterval(pollInterval.current);
    };
  }, [selectedJobId]);

  const handleAction = async (action: 'pause' | 'resume' | 'terminate') => {
    if (!selectedJobId) return;
    
    if (action === 'terminate') {
      showConfirm({
        title: "终止任务",
        message: "确定要终止此任务吗？终止后不可恢复。",
        confirmText: "终止",
        cancelText: "取消",
        onConfirm: async () => {
          try {
            await controlBackgroundJob(selectedJobId, action);
            showToast("任务已终止", "success");
            await fetchJobDetail(selectedJobId);
            await fetchJobs();
          } catch (err) {
            showToast(`操作失败: ` + String(err), "error");
          }
        }
      });
      return;
    }

    try {
      await controlBackgroundJob(selectedJobId, action);
      showToast(action === 'pause' ? "任务已暂停" : "任务已恢复", "success");
      await fetchJobDetail(selectedJobId);
      await fetchJobs();
    } catch (err) {
      showToast(`操作失败: ` + String(err), "error");
    }
  };

  const filteredJobs = jobs.filter(j => statusFilter === 'all' || j.status === statusFilter)
                           .sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime());

  // Group jobs by relative date
  const groupedJobs: Record<string, any[]> = {};
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const yesterday = new Date(today);
  yesterday.setDate(yesterday.getDate() - 1);
  const lastWeek = new Date(today);
  lastWeek.setDate(lastWeek.getDate() - 7);

  filteredJobs.forEach(j => {
    const jobDate = new Date(j.created_at);
    let groupKey = '更早';
    if (jobDate >= today) {
      groupKey = '今天';
    } else if (jobDate >= yesterday) {
      groupKey = '昨天';
    } else if (jobDate >= lastWeek) {
      groupKey = '近7天';
    }
    
    if (!groupedJobs[groupKey]) {
      groupedJobs[groupKey] = [];
    }
    groupedJobs[groupKey].push(j);
  });

  const groupOrder = ['今天', '昨天', '近7天', '更早'];

  return (
    <div className="page-container">
      <div className="page-header">
        <h2>后台运行</h2>
        <p>监控长程异步任务与后台调度作业，管理它们的生命周期状态。</p>
      </div>

      <div className="page-content runtime-content">
        <div className="runtime-list-section" style={{ display: 'flex', flexDirection: 'column' }}>
          <div className="runtime-section-header" style={{ marginBottom: '16px' }}>
            <div>
              <h3>任务列表</h3>
              <span>实时监控的后台作业</span>
            </div>
          </div>
          
          <div style={{ marginBottom: '12px' }}>
            <select 
              value={statusFilter} 
              onChange={e => setStatusFilter(e.target.value)}
              style={{ width: '100%', padding: '8px 12px', border: '1px solid #e2e8f0', borderRadius: '8px', background: 'white' }}
            >
              <option value="all">所有状态</option>
              <option value="running">运行中 (Running)</option>
              <option value="pending">排队中 (Pending)</option>
              <option value="paused">已暂停 (Paused)</option>
              <option value="completed">已完成 (Completed)</option>
              <option value="failed">已失败 (Failed)</option>
              <option value="terminated">已终止 (Terminated)</option>
            </select>
          </div>

          <div className="runtime-list" style={{ flex: 1, overflowY: 'auto' }}>
            {filteredJobs.length === 0 ? (
              <div className="empty-state">暂无符合条件的任务</div>
            ) : (
              groupOrder.map(group => {
                const groupItems = groupedJobs[group];
                if (!groupItems || groupItems.length === 0) return null;
                
                return (
                  <div key={group} className="runtime-group" style={{ marginBottom: '16px' }}>
                    <div className="runtime-group-title" style={{ fontSize: '12px', fontWeight: 600, color: '#64748b', marginBottom: '8px', padding: '0 4px', textTransform: 'uppercase' }}>
                      {group} ({groupItems.length})
                    </div>
                    {groupItems.map((j) => {
                      const isActive = selectedJobId === j.job_id;
                      const tone = j.status === 'completed' ? 'success' : j.status === 'running' ? 'warning' : j.status === 'failed' ? 'error' : 'muted';
                      
                      return (
                        <button
                          key={j.job_id}
                          className={`runtime-list-item ${isActive ? 'active' : ''}`}
                          onClick={() => setSelectedJobId(j.job_id)}
                          style={{ marginBottom: '4px' }}
                        >
                          <div className="runtime-item-main">
                            <span className="runtime-item-title">{j.name || j.job_id}</span>
                            <span className="runtime-item-meta">{j.job_type || 'one_off'}</span>
                          </div>
                          <span className={`status-pill ${tone}`}>{j.status}</span>
                        </button>
                      );
                    })}
                  </div>
                );
              })
            )}
          </div>
        </div>

        <div className="runtime-detail-section">
          <div className="runtime-section-header">
            <h3>任务详情</h3>
            <span>作业的执行细节与控制</span>
          </div>
          
          {!selectedJobId ? (
            <div className="empty-state" style={{ height: '100%', borderRadius: 0, border: 'none' }}>请在左侧选择一个任务查看详情</div>
          ) : loading && !jobDetail ? (
            <div className="empty-state" style={{ height: '100%', borderRadius: 0, border: 'none' }}>加载中...</div>
          ) : jobDetail ? (
            <div className="runtime-detail-content">
              <div className="runtime-detail-card">
                <div className="detail-card-row">
                  <span className="detail-label">Job ID</span>
                  <span className="detail-value font-mono">{jobDetail.job.job_id}</span>
                </div>
                <div className="detail-card-row">
                  <span className="detail-label">状态</span>
                  <span className={`status-pill ${jobDetail.job.status === 'completed' ? 'success' : jobDetail.job.status === 'running' ? 'warning' : jobDetail.job.status === 'failed' ? 'error' : 'muted'}`}>
                    {jobDetail.job.status}
                  </span>
                </div>
                <div className="detail-card-row">
                  <span className="detail-label">类型</span>
                  <span className="detail-value">{jobDetail.job.schedule_type || 'one_off'}</span>
                </div>
                <div className="detail-card-row">
                  <span className="detail-label">名称</span>
                  <span className="detail-value">{jobDetail.job.name || "无"}</span>
                </div>
                <div className="detail-card-row">
                  <span className="detail-label">创建时间</span>
                  <span className="detail-value">{new Date(jobDetail.job.created_at).toLocaleString()}</span>
                </div>
                {jobDetail.job.error && (
                  <div className="detail-card-row" style={{ borderTop: '1px dashed #f1f5f9', marginTop: '8px', paddingTop: '8px' }}>
                    <span className="detail-label text-error">错误信息</span>
                    <span className="detail-value text-error" style={{ fontSize: '13px' }}>
                      {typeof jobDetail.job.error === 'string' ? jobDetail.job.error.split('\n')[0] : JSON.stringify(jobDetail.job.error)}
                      <br/>
                      <span style={{ fontSize: '12px', color: '#94a3b8' }}>建议：请检查输入参数或关联依赖是否正确配置。</span>
                    </span>
                  </div>
                )}
              </div>

              <div className="runtime-actions">
                {jobDetail.job.status === 'running' && (
                  <button className="btn btn-secondary" onClick={() => handleAction('pause')}>
                    暂停任务
                  </button>
                )}
                {jobDetail.job.status === 'paused' && (
                  <button className="btn btn-primary" onClick={() => handleAction('resume')}>
                    恢复任务
                  </button>
                )}
                {['failed', 'terminated', 'completed'].includes(jobDetail.job.status) && (
                  <button className="btn btn-primary" onClick={() => handleAction('resume')}>
                    重新执行 (恢复)
                  </button>
                )}
                {['running', 'paused', 'pending'].includes(jobDetail.job.status) && (
                  <button className="btn btn-danger" onClick={() => handleAction('terminate')}>
                    终止任务
                  </button>
                )}
              </div>

              {jobDetail.runs?.length > 0 && (
                <div className="runtime-runs-section">
                  <h4 className="runs-title">关联执行轨迹 (Runs)</h4>
                  <div className="runs-timeline">
                    {jobDetail.runs.map((r: any, idx: number) => (
                      <div key={idx} className="run-timeline-item" style={{ padding: '12px', border: '1px solid #e2e8f0', borderRadius: '8px', marginBottom: '8px', background: 'white' }}>
                        <div className="run-timeline-content" style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                          <div className="run-timeline-header" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                              <span className="run-id font-mono text-primary"><a href={`/tracking?run_id=${r.run_id}`} className="hover:underline">{r.run_id.substring(0, 8)}...</a></span>
                              <span className={`status-pill ${r.status === 'completed' ? 'success' : r.status === 'running' ? 'warning' : r.status === 'failed' ? 'error' : 'muted'}`} style={{ fontSize: '11px', padding: '2px 6px' }}>
                                {r.status}
                              </span>
                            </div>
                            <div className="run-timeline-meta" style={{ fontSize: '12px', color: '#94a3b8' }}>
                              {new Date(r.created_at).toLocaleString()}
                            </div>
                          </div>
                          
                          {r.error && (
                            <div style={{ fontSize: '13px', color: '#ef4444', background: '#fef2f2', padding: '8px', borderRadius: '4px' }}>
                              {typeof r.error === 'string' ? r.error.split('\n')[0] : "执行失败"}
                            </div>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="empty-state" style={{ height: '100%', borderRadius: 0, border: 'none' }}>获取任务详情失败</div>
          )}
        </div>
      </div>
    </div>
  );
}
