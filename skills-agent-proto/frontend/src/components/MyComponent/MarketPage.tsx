import React from 'react';
import './MarketPage.css';

const MarketPage = () => {
  return (
    <div className="market-content">
      <h2>市场</h2>
      <p>浏览系统预设与市场发布能力，通过页面切换应用与技能。</p>
      <div className="market-list">
        <div className="market-item">酒店筛选与预算控制</div>
        <div className="market-item">多平台商品推荐</div>
        <div className="market-item">实时折扣监控</div>
      </div>
    </div>
  );
};

export default MarketPage;