import "./PlanCard.css";

export default function PlanCard() {
  return (
    <div className="plan-card">
      <div className="card-title">杭州两天出差方案</div>
      <div className="card-desc">自动聚合酒店、攻略和执行轨迹的前端卡片占位。</div>
      <div className="plan-section">
        <div className="section-title">当前用途</div>
        <div className="section-content">
          该组件保留自旧分支，用作结果卡片和方案摘要的样式基座；后续可直接接入真实 FinalResult。
        </div>
      </div>
      <div className="card-buttons">
        <button className="btn primary">查看结果</button>
        <button className="btn secondary">导出</button>
      </div>
    </div>
  );
}
