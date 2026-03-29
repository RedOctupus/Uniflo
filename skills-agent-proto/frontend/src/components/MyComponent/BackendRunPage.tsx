import React from 'react';
import './BackendRunPage.css';

const BackendRunPage = () => {
  return (
    <div className="backend-run-content">
      <div className="backend-run-header">
        <h2>后台运行</h2>
        <span>前端 UI 原型展示</span>
      </div>

      <div className="backend-run-list">
        <div className="backend-run-item">
          <div>
            <div className="backend-run-title">周末低价酒店追踪 Agent</div>
            <div className="backend-run-sub">每 6 小时执行一次</div>
          </div>
          <span className="tag running">运行中</span>
        </div>

        <div className="backend-run-item">
          <div>
            <div className="backend-run-title">旅行信息更新 Workflow</div>
            <div className="backend-run-sub">明天 09:00</div>
          </div>
          <span className="tag pending">待下次执行</span>
        </div>

        <div className="backend-run-item">
          <div>
            <div className="backend-run-title">商品价格监控 Agent</div>
            <div className="backend-run-sub">手动恢复</div>
          </div>
          <span className="tag stopped">暂停</span>
        </div>
      </div>
    </div>
  );
};

export default BackendRunPage;
