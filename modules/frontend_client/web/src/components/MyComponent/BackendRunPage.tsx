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
    const interval = setInterval(fetchJobs, 10000);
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

  return (
    <div className="page-container">
      <div className="page-header">
        <h2>后台运行</h2>
        <p>监控长程异步任务与后台调度作业，管理它们的生命周期状态。</p>
      </div>

      <div className="page-content runtime-content">
        <div className="runtime-list-section">
          <div className="runtime-section-header">
            <h3>任务列表</h3>
            <span>实时监控的后台作业</span>
          </div>
          <div className="runtime-list">
            {jobs.length === 0 ? (
              <div className="empty-state">暂无后台任务</div>
            ) : (
              jobs.map((j) => {
                const isActive = selectedJobId === j.job_id;
                const tone = j.status === 'completed' ? 'success' : j.status === 'running' ? 'warning' : j.status === 'failed' ? 'error' : 'muted';
                
                return (
                  <button
                    key={j.job_id}
                    className={`runtime-list-item ${isActive ? 'active' : ''}`}
                    onClick={() => setSelectedJobId(j.job_id)}
                  >
                    <div className="runtime-item-main">
                      <span className="runtime-item-title">{j.name || j.job_id}</span>
                      <span className="runtime-item-meta">{j.job_type}</span>
                    </div>
                    <span className={`status-pill ${tone}`}>{j.status}</span>
                  </button>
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
                  <span className="detail-label">Status</span>
                  <span className={`status-pill ${jobDetail.job.status === 'completed' ? 'success' : jobDetail.job.status === 'running' ? 'warning' : jobDetail.job.status === 'failed' ? 'error' : 'muted'}`}>
                    {jobDetail.job.status}
                  </span>
                </div>
                <div className="detail-card-row">
                  <span className="detail-label">Job Type</span>
                  <span className="detail-value">{jobDetail.job.job_type}</span>
                </div>
                <div className="detail-card-row">
                  <span className="detail-label">Name</span>
                  <span className="detail-value">{jobDetail.job.name || "无"}</span>
                </div>
                <div className="detail-card-row">
                  <span className="detail-label">Created At</span>
                  <span className="detail-value">{new Date(jobDetail.job.created_at).toLocaleString()}</span>
                </div>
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
                      <div key={idx} className="run-timeline-item">
                        <div className="run-timeline-icon"></div>
                        <div className="run-timeline-content">
                          <div className="run-timeline-header">
                            <span className="run-id font-mono">{r.run_id}</span>
                            <span className={`status-pill ${r.status === 'completed' ? 'success' : r.status === 'running' ? 'warning' : r.status === 'failed' ? 'error' : 'muted'}`}>
                              {r.status}
                            </span>
                          </div>
                          <div className="run-timeline-meta">
                            {r.entry_type} | {new Date(r.created_at).toLocaleString()}
                          </div>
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
