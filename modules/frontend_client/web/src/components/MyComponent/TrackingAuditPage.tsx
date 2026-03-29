import "./TrackingAuditPage.css";

export default function TrackingAuditPage() {
  return (
    <div className="tracking-audit-content">
      <div className="tracking-audit-header">
        <h2>轨迹与审计</h2>
        <span>当前后端还没有任务列表接口，这一页先保留为可加载骨架。</span>
      </div>
      <div className="tracking-audit-wrapper">
        <div className="tracking-list">
          <h3>轨迹列表</h3>
          <p>后续可接任务列表与 trace 明细接口。</p>
          <div className="tracking-item running">
            <div>
              <div className="tracking-title">等待后端列表接口</div>
              <div className="tracking-meta">页面已迁入，能力待补</div>
              <div className="tracking-source">当前不伪造后端数据</div>
            </div>
            <span>占位</span>
          </div>
        </div>
        <div className="tracking-details">
          <h3>轨迹详情</h3>
          <p>当前主链的 trace 已可通过 workflow 接口获取，后续可在这里做完整时间线和 step 详情展示。</p>
        </div>
      </div>
    </div>
  );
}
