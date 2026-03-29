import React from 'react';
import './PlanCard.css';

const PlanCard = () => {
  return (
    <div className="plan-card">
      <div className="card-title">北京3天2晚旅行方案</div>
      <div className="card-desc">
        预算：3000元 / 2人 • 经典景点 + 美食体验
      </div>

      <div className="plan-section">
        <div className="section-title">Day1 抵达北京 → 天安门 → 故宫 → 王府井</div>
        <div className="section-content">
          上午：抵达北京，入住酒店<br />
          中午：前门大街品尝北京烤鸭<br />
          下午：天安门广场 + 故宫博物院<br />
          晚上：王府井步行街逛街吃小吃
        </div>
      </div>

      <div className="plan-section">
        <div className="section-title">Day2 八达岭长城 → 南锣鼓巷</div>
        <div className="section-content">
          上午：八达岭长城一日游<br />
          下午：返回市区休息<br />
          晚上：南锣鼓巷老北京胡同体验
        </div>
      </div>

      <div className="plan-section">
        <div className="section-title">Day3 颐和园 → 返程</div>
        <div className="section-content">
          上午：颐和园皇家园林<br />
          中午：特色京味午餐<br />
          下午：收拾行李，结束行程
        </div>
      </div>

      <div className="card-buttons">
        <button className="btn primary">查看详细攻略</button>
        <button className="btn secondary">导出方案</button>
      </div>
    </div>
  );
};

export default PlanCard;