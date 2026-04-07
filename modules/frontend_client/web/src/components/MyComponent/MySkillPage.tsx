import { useEffect, useState } from "react";
import { listUserSkillAssets, deleteUserSkillAsset } from "../../services/api";
import type { UserSkillAsset } from "../../services/api";
import { useFeedback } from "./FeedbackContext";
import "./MySkillPage.css";

export default function MySkillPage() {
  const [skills, setSkills] = useState<UserSkillAsset[]>([]);
  const [loading, setLoading] = useState(true);
  const { showToast, showConfirm } = useFeedback();

  async function loadSkills() {
    setLoading(true);
    try {
      const data = await listUserSkillAssets();
      setSkills(data);
    } catch (err) {
      console.error("加载技能资产失败:", err);
      showToast("加载技能资产失败", "error");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadSkills();
  }, []);

  function handleDelete(assetId: string) {
    showConfirm({
      title: "删除技能",
      message: "确定要删除此技能资产吗？此操作不可恢复。",
      confirmText: "删除",
      cancelText: "取消",
      onConfirm: async () => {
        try {
          await deleteUserSkillAsset(assetId);
          showToast("删除成功", "success");
          await loadSkills();
        } catch (err) {
          console.error("删除技能资产失败:", err);
          showToast("删除失败，请重试", "error");
        }
      }
    });
  }

  return (
    <div className="my-skill-container">
      <div className="my-skill-header" style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: '16px' }}>
        <button className="btn btn-secondary" onClick={loadSkills}>刷新列表</button>
      </div>

      {loading ? (
        <div className="empty-state">加载中...</div>
      ) : skills.length === 0 ? (
        <div className="empty-state">
          <p>暂无技能资产</p>
          <p style={{ fontSize: 12, marginTop: 8 }}>请前往“市场”安装基础技能。</p>
        </div>
      ) : (
        <div className="skill-grid" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))', gap: '16px' }}>
          {skills.map((skill) => (
            <div key={skill.asset_id} className="skill-card" style={{ 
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
                <h3 style={{ margin: '0 0 12px 0', fontSize: '16px', fontWeight: 600, color: '#0f172a' }}>
                  {skill.display_name || skill.skill_id}
                </h3>
                <div style={{ fontSize: '13px', color: '#64748b', marginBottom: '16px', lineHeight: '1.6' }}>
                  <div><strong style={{ color: '#0f172a' }}>Skill ID:</strong> <span className="font-mono">{skill.skill_id}</span></div>
                  <div style={{ marginTop: '4px' }}>
                    <strong style={{ color: '#0f172a' }}>来源:</strong> {skill.installed_from_market_id ? (
                      <span className="status-pill success" style={{ marginLeft: '6px' }}>市场安装</span>
                    ) : (
                      <span className="status-pill muted" style={{ marginLeft: '6px' }}>本地/未知</span>
                    )}
                  </div>
                  {skill.installed_from_market_id && (
                    <div style={{ marginTop: '4px' }}><strong style={{ color: '#0f172a' }}>市场 ID:</strong> <span className="font-mono">{skill.installed_from_market_id}</span></div>
                  )}
                </div>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', borderTop: '1px solid #f1f5f9', paddingTop: '16px' }}>
                <div style={{ fontSize: '12px', color: '#94a3b8' }}>
                  {new Date(skill.created_at).toLocaleDateString()}
                </div>
                <button 
                  className="btn btn-danger"
                  onClick={() => handleDelete(skill.asset_id)}
                >
                  删除
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
