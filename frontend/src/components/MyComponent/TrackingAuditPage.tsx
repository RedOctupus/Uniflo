import React from 'react';
import './TrackingAuditPage.css';

const TrackingAuditPage = () => {
  return (
    <div className="tracking-audit-content">
      <div className="tracking-audit-header">
        <h2>轨迹与审计</h2>
        <span>前端 UI 原型展示</span>
      </div>

      <div className="tracking-audit-wrapper">
        <div className="tracking-list">
          <h3>轨迹列表</h3>
          <p>先选择一个任务轨迹，再查看该任务的调用明细。</p>
          <div className="tracking-item completed">
            <div>
              <div className="tracking-title">广州周边低预算周末旅行方案</div>
              <div className="tracking-meta">TASK-2026-031 · 2026-03-21 20:18</div>
              <div className="tracking-source">周末旅行规划 · 复用预设 Workflow</div>
            </div>
            <span>已完成</span>
          </div>

          <div className="tracking-item completed">
            <div>
              <div className="tracking-title">300 元以内礼物推荐</div>
              <div className="tracking-meta">TASK-2026-029 · 2026-03-20 18:42</div>
              <div className="tracking-source">礼物推荐助手 · 调用个人 Workflow</div>
            </div>
            <span>已完成</span>
          </div>

          <div className="tracking-item running">
            <div>
              <div className="tracking-title">深圳周末酒店价格监控</div>
              <div className="tracking-meta">TASK-2026-026 · 2026-03-19 09:00</div>
              <div className="tracking-source">价格追踪 Workflow · 后台长期运行</div>
            </div>
            <span>运行中</span>
          </div>
        </div>

        <div className="tracking-details">
          <h3>轨迹详情</h3>
          <p>查看选中任务中系统如何解析需求、检索已有能力并完成执行。</p>
          <div className="detail-card">
            <div className="detail-row"><strong>任务 ID</strong><span>TASK-2026-031</span></div>
            <div className="detail-row"><strong>Workflow</strong><span>周末旅行规划</span></div>
            <div className="detail-row"><strong>调用模式</strong><span>复用预设 Workflow</span></div>
            <div className="detail-row"><strong>执行时间</strong><span>2026-03-21 20:18</span></div>
          </div>

          <div className="step-list">
            <div className="step-item">
              <div className="step-num">01</div>
              <div className="step-info">
                <div className="step-title">需求解析 Agent</div>
                <div className="step-sub">识别为旅行规划场景</div>
              </div>
              <span className="step-status success">成功</span>
            </div>

            <div className="step-item">
              <div className="step-num">02</div>
              <div className="step-info">
                <div className="step-title">Workflow 检索器</div>
                <div className="step-sub">命中预设 Workflow：周末旅行规划</div>
              </div>
              <span className="step-status success">成功</span>
            </div>

            <div className="step-item">
              <div className="step-num">03</div>
              <div className="step-info">
                <div className="step-title">酒店搜索 Skill</div>
                <div className="step-sub">返回 12 条候选结果</div>
              </div>
              <span className="step-status success">成功</span>
            </div>

            <div className="step-item">
              <div className="step-num">04</div>
              <div className="step-info">
                <div className="step-title">景点筛选 Skill</div>
                <div className="step-sub">返回 8 条候选结果</div>
              </div>
              <span className="step-status success">成功</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default TrackingAuditPage;
