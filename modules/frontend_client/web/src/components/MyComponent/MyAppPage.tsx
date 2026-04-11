import { useEffect, useState } from "react";
import { listSecondLevelSkills, deleteSecondLevelSkill, publishMarketItem, updateSecondLevelSkillAsset, createBackgroundJob, getBackgroundJobs } from "../../services/api";
import type { SecondLevelSkillAsset } from "../../services/api";
import { useFeedback } from "./FeedbackContext";
import "./MyAppPage.css";

export default function MyAppPage() {
  const [assets, setAssets] = useState<SecondLevelSkillAsset[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedAsset, setSelectedAsset] = useState<SecondLevelSkillAsset | null>(null);

  const [publishingAsset, setPublishingAsset] = useState<SecondLevelSkillAsset | null>(null);
  const [publishName, setPublishName] = useState("");
  const [publishDesc, setPublishDesc] = useState("");
  const [isPublishing, setIsPublishing] = useState(false);

  const [editingAsset, setEditingAsset] = useState<SecondLevelSkillAsset | null>(null);
  const [editName, setEditName] = useState("");
  const [isEditing, setIsEditing] = useState(false);

  const [triggeringAsset, setTriggeringAsset] = useState<SecondLevelSkillAsset | null>(null);
  const [taskName, setTaskName] = useState("");
  const [isTriggering, setIsTriggering] = useState(false);

  const [recentJobs, setRecentJobs] = useState<any[]>([]);

  const { showToast, showConfirm } = useFeedback();

  async function loadAssets() {
    setLoading(true);
    try {
      const data = await listSecondLevelSkills();
      setAssets(data);
    } catch (err) {
      console.error("加载应用资产失败:", err);
      showToast("加载应用失败", "error");
    } finally {
      setLoading(false);
    }
  }

  async function loadRecentJobs(asset: SecondLevelSkillAsset) {
    try {
      const jobs = await getBackgroundJobs();
      const filtered = jobs.filter(j => j.template_id === asset.second_level_skill_id);
      setRecentJobs(filtered.sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime()).slice(0, 5));
    } catch (err) {
      console.error("Failed to load jobs", err);
    }
  }

  useEffect(() => {
    loadAssets();
  }, []);

  function handleDelete(assetId: string) {
    showConfirm({
      title: "删除应用",
      message: "确定要删除此应用吗？此操作不可恢复。",
      confirmText: "删除",
      cancelText: "取消",
      onConfirm: async () => {
        try {
          await deleteSecondLevelSkill(assetId);
          showToast("删除成功", "success");
          await loadAssets();
        } catch (err) {
          console.error("删除应用资产失败:", err);
          showToast("删除失败，请重试", "error");
        }
      }
    });
  }

  function handleOpenPublish(asset: SecondLevelSkillAsset) {
    setPublishingAsset(asset);
    setPublishName(asset.name || asset.display_name || "");
    setPublishDesc(asset.description || "");
  }

  function handleOpenEdit(asset: SecondLevelSkillAsset) {
    setEditingAsset(asset);
    setEditName(asset.display_name || asset.name || "");
  }

  function handleOpenTrigger(asset: SecondLevelSkillAsset) {
    setTriggeringAsset(asset);
    setTaskName(`${asset.display_name || asset.name} - 任务`);
  }

  async function handlePublish() {
    if (!publishingAsset) return;
    if (!publishName) {
      showToast("请输入名称", "info");
      return;
    }
    
    setIsPublishing(true);
    try {
      await publishMarketItem(
        publishingAsset.asset_id,
        "second_level_skill",
        publishName,
        publishDesc
      );
      showToast("发布成功，请前往市场查看！", "success");
      setPublishingAsset(null);
      await loadAssets();
    } catch (err) {
      showToast("发布失败: " + (err instanceof Error ? err.message : String(err)), "error");
    } finally {
      setIsPublishing(false);
    }
  }

  async function handleEdit() {
    if (!editingAsset) return;
    if (!editName) {
      showToast("请输入名称", "info");
      return;
    }
    
    setIsEditing(true);
    try {
      await updateSecondLevelSkillAsset(editingAsset.asset_id, editName);
      showToast("更新成功", "success");
      setEditingAsset(null);
      await loadAssets();
      if (selectedAsset?.asset_id === editingAsset.asset_id) {
        setSelectedAsset({ ...selectedAsset, display_name: editName });
      }
    } catch (err) {
      showToast("更新失败: " + (err instanceof Error ? err.message : String(err)), "error");
    } finally {
      setIsEditing(false);
    }
  }

  async function handleTrigger() {
    if (!triggeringAsset) return;
    if (!taskName) {
      showToast("请输入任务名称", "info");
      return;
    }
    
    setIsTriggering(true);
    try {
      await createBackgroundJob(triggeringAsset.second_level_skill_id, taskName);
      showToast("任务已触发，请前往后台运行页查看！", "success");
      setTriggeringAsset(null);
      if (selectedAsset?.asset_id === triggeringAsset.asset_id) {
        await loadRecentJobs(selectedAsset);
      }
    } catch (err) {
      showToast("触发失败: " + (err instanceof Error ? err.message : String(err)), "error");
    } finally {
      setIsTriggering(false);
    }
  }

  function formatSummary(summary: Record<string, unknown> | undefined) {
    if (!summary) return "无";
    return JSON.stringify(summary, null, 2);
  }

  return (
    <div className="my-app-container">
      <div className="my-app-header" style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: '16px' }}>
        <button className="btn btn-secondary" onClick={loadAssets}>刷新列表</button>
      </div>

      {loading ? (
        <div className="empty-state">加载中...</div>
      ) : assets.length === 0 ? (
        <div className="empty-state">
          <p>暂无应用资产</p>
          <p style={{ fontSize: 12, marginTop: 8 }}>请在“对话”页尝试生成应用并保存。</p>
        </div>
      ) : (
        <div className="app-grid" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))', gap: '16px' }}>
          {assets.map((asset) => (
            <div key={asset.asset_id} className="app-card" style={{ 
              border: '1px solid #e2e8f0', 
              borderRadius: '16px', 
              padding: '20px', 
              background: 'white',
              boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.05)',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between'
            }}>
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '8px' }}>
                  <h3 style={{ margin: 0, fontSize: '16px', fontWeight: 600, color: '#0f172a' }}>{asset.display_name || asset.name}</h3>
                  <span className={`status-pill ${asset.status === 'active' ? 'success' : 'muted'}`}>{asset.status || '未知'}</span>
                </div>
                <p style={{ margin: '0 0 16px 0', fontSize: '14px', color: '#64748b', display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
                  {asset.description || "暂无描述"}
                </p>
                <div style={{ fontSize: '12px', color: '#94a3b8', marginBottom: '16px' }}>
                  <div style={{ marginBottom: '4px' }}>来源: {asset.source_run_id ? <a href={`/tracking?run_id=${asset.source_run_id}`} className="font-mono text-primary hover:underline">{asset.source_run_id.substring(0,8)}...</a> : "未知"}</div>
                  <div>创建于: {new Date(asset.asset_created_at).toLocaleString()}</div>
                </div>
              </div>
              <div style={{ display: 'flex', gap: '8px', borderTop: '1px solid #f1f5f9', paddingTop: '16px', flexWrap: 'wrap' }}>
                <button className="btn btn-secondary" style={{ flex: '1 1 45%', padding: '6px' }} onClick={() => { setSelectedAsset(asset); loadRecentJobs(asset); }}>详情</button>
                <button className="btn btn-secondary" style={{ flex: '1 1 45%', padding: '6px' }} onClick={() => handleOpenTrigger(asset)}>运行</button>
                <button className="btn btn-primary" style={{ flex: '1 1 45%', padding: '6px' }} onClick={() => handleOpenPublish(asset)}>发布</button>
                <button className="btn btn-danger" style={{ flex: '1 1 45%', padding: '6px' }} onClick={() => handleDelete(asset.asset_id)}>删除</button>
              </div>
            </div>
          ))}
        </div>
      )}

      {selectedAsset && (
        <div className="modal-overlay" onClick={() => setSelectedAsset(null)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()} style={{ width: '600px', maxWidth: '90vw' }}>
            <div className="modal-header">
              <h3 className="modal-title">应用详情</h3>
              <div style={{ display: 'flex', gap: '8px' }}>
                <button className="btn btn-secondary" style={{ padding: '4px 8px', fontSize: '12px' }} onClick={() => handleOpenEdit(selectedAsset)}>编辑</button>
                <button className="btn-close" onClick={() => setSelectedAsset(null)}>&times;</button>
              </div>
            </div>
            <div className="modal-body" style={{ maxHeight: '70vh', overflowY: 'auto' }}>
              <div className="detail-section">
                <div className="detail-label">名称</div>
                <div className="detail-value">{selectedAsset.display_name || selectedAsset.name}</div>
              </div>
              <div className="detail-section">
                <div className="detail-label">描述</div>
                <div className="detail-value">{selectedAsset.description || "无"}</div>
              </div>
              <div className="detail-section">
                <div className="detail-label">来源 Run ID</div>
                <div className="detail-value font-mono">
                  {selectedAsset.source_run_id ? <a href={`/tracking?run_id=${selectedAsset.source_run_id}`} className="text-primary hover:underline">{selectedAsset.source_run_id}</a> : "无"}
                </div>
              </div>
              <div className="detail-section">
                <div className="detail-label">状态</div>
                <div className="detail-value">
                  <span className={`status-pill ${selectedAsset.status === 'active' ? 'success' : 'muted'}`}>{selectedAsset.status}</span>
                </div>
              </div>

              <div className="detail-section" style={{ marginTop: '24px' }}>
                <div className="detail-label" style={{ borderBottom: '1px solid #e2e8f0', paddingBottom: '8px', marginBottom: '8px' }}>最近运行记录 (Jobs)</div>
                {recentJobs.length === 0 ? (
                  <div className="detail-value text-muted" style={{ fontSize: '13px' }}>暂无后台运行记录</div>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                    {recentJobs.map(job => (
                      <div key={job.job_id} style={{ display: 'flex', justifyContent: 'space-between', fontSize: '13px', padding: '8px', background: '#f8fafc', borderRadius: '6px' }}>
                        <div>
                          <div style={{ fontWeight: 500 }}>{job.name || job.job_id}</div>
                          <div style={{ color: '#64748b', fontSize: '12px' }}>{new Date(job.created_at).toLocaleString()}</div>
                        </div>
                        <div>
                          <span className={`status-pill ${job.status === 'completed' ? 'success' : job.status === 'running' ? 'warning' : job.status === 'failed' ? 'error' : 'muted'}`} style={{ fontSize: '11px' }}>
                            {job.status}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="detail-section" style={{ marginTop: '24px' }}>
                <div className="detail-label" style={{ borderBottom: '1px solid #e2e8f0', paddingBottom: '8px', marginBottom: '8px' }}>接口契约</div>
                <div style={{ marginBottom: '12px' }}>
                  <div className="detail-label" style={{ fontSize: '12px' }}>输入摘要 (Input Contract)</div>
                  <div className="detail-value font-mono" style={{ whiteSpace: 'pre-wrap', fontSize: '12px', background: '#f1f5f9', padding: '8px', borderRadius: '4px' }}>{formatSummary(selectedAsset.input_contract_summary)}</div>
                </div>
                <div style={{ marginBottom: '12px' }}>
                  <div className="detail-label" style={{ fontSize: '12px' }}>输出摘要 (Output Contract)</div>
                  <div className="detail-value font-mono" style={{ whiteSpace: 'pre-wrap', fontSize: '12px', background: '#f1f5f9', padding: '8px', borderRadius: '4px' }}>{formatSummary(selectedAsset.output_contract_summary)}</div>
                </div>
                <div>
                  <div className="detail-label" style={{ fontSize: '12px' }}>依赖能力摘要 (Dependency)</div>
                  <div className="detail-value font-mono" style={{ whiteSpace: 'pre-wrap', fontSize: '12px', background: '#f1f5f9', padding: '8px', borderRadius: '4px' }}>{formatSummary(selectedAsset.dependency_summary)}</div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {editingAsset && (
        <div className="modal-overlay" onClick={() => setEditingAsset(null)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3 className="modal-title">编辑应用信息</h3>
              <button className="btn-close" onClick={() => setEditingAsset(null)}>&times;</button>
            </div>
            <div className="modal-body">
              <div className="detail-section" style={{ marginBottom: '24px' }}>
                <div className="detail-label" style={{ marginBottom: '8px' }}>应用名称</div>
                <input 
                  type="text" 
                  value={editName} 
                  onChange={e => setEditName(e.target.value)}
                  style={{ width: '100%', padding: '8px 12px', borderRadius: '8px', border: '1px solid #e2e8f0', outline: 'none' }}
                />
              </div>
              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '12px' }}>
                <button className="btn btn-secondary" onClick={() => setEditingAsset(null)}>取消</button>
                <button className="btn btn-primary" onClick={handleEdit} disabled={isEditing}>
                  {isEditing ? '保存中...' : '保存'}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {triggeringAsset && (
        <div className="modal-overlay" onClick={() => setTriggeringAsset(null)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3 className="modal-title">触发后台任务</h3>
              <button className="btn-close" onClick={() => setTriggeringAsset(null)}>&times;</button>
            </div>
            <div className="modal-body">
              <div className="detail-section" style={{ marginBottom: '24px' }}>
                <div className="detail-label" style={{ marginBottom: '8px' }}>任务名称</div>
                <input 
                  type="text" 
                  value={taskName} 
                  onChange={e => setTaskName(e.target.value)}
                  style={{ width: '100%', padding: '8px 12px', borderRadius: '8px', border: '1px solid #e2e8f0', outline: 'none' }}
                />
              </div>
              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '12px' }}>
                <button className="btn btn-secondary" onClick={() => setTriggeringAsset(null)}>取消</button>
                <button className="btn btn-primary" onClick={handleTrigger} disabled={isTriggering}>
                  {isTriggering ? '触发中...' : '确认触发'}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {publishingAsset && (
        <div className="modal-overlay" onClick={() => setPublishingAsset(null)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3 className="modal-title">发布应用到市场</h3>
              <button className="btn-close" onClick={() => setPublishingAsset(null)}>&times;</button>
            </div>
            <div className="modal-body">
              <div className="detail-section" style={{ marginBottom: '16px' }}>
                <div className="detail-label" style={{ marginBottom: '8px' }}>应用名称</div>
                <input 
                  type="text" 
                  value={publishName} 
                  onChange={e => setPublishName(e.target.value)}
                  style={{ width: '100%', padding: '8px 12px', borderRadius: '8px', border: '1px solid #e2e8f0', outline: 'none' }}
                />
              </div>
              <div className="detail-section" style={{ marginBottom: '24px' }}>
                <div className="detail-label" style={{ marginBottom: '8px' }}>应用描述</div>
                <textarea 
                  value={publishDesc} 
                  onChange={e => setPublishDesc(e.target.value)}
                  style={{ width: '100%', padding: '8px 12px', borderRadius: '8px', border: '1px solid #e2e8f0', outline: 'none', minHeight: '80px', resize: 'vertical' }}
                />
              </div>
              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '12px' }}>
                <button className="btn btn-secondary" onClick={() => setPublishingAsset(null)}>
                  取消
                </button>
                <button className="btn btn-primary" onClick={handlePublish} disabled={isPublishing}>
                  {isPublishing ? '发布中...' : '确认发布'}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
