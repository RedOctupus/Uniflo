import React from 'react';
import './WorkflowSkillsPage.css';

const WorkflowSkillsPage = () => {
  return (
    <div className="workflow-skills-content">
      <div className="workflow-skills-header">
        <h2>工作流与 Skills</h2>
        <span className="workflow-skills-subtitle">前端 UI 原型展示</span>
      </div>

      <div className="workflow-skills-tabs">
        <button className="workflow-tab active">Workflows</button>
        <button className="workflow-tab">Skills</button>
      </div>

      <div className="workflow-skills-list">
        <div className="workflow-card">
          <div className="workflow-card-title">周末旅行规划</div>
          <div className="workflow-card-meta">我的 Workflow · 最近 3 次使用</div>
          <span className="workflow-badge">已保存</span>
        </div>

        <div className="workflow-card">
          <div className="workflow-card-title">礼物推荐助手</div>
          <div className="workflow-card-meta">我的 Workflow · 最近 1 次使用</div>
          <span className="workflow-badge">已保存</span>
        </div>
      </div>
    </div>
  );
};

export default WorkflowSkillsPage;
