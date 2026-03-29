import React from 'react';
import './SettingsPage.css';

const SettingsPage = () => {
  const dataSources = [
    { label: 'xxx / xxx', desc: '商品、价格、店铺信息', status: '已接入' },
    { label: 'xxx', desc: '酒店、景点、旅行信息', status: '已接入' },
    { label: 'xxx', desc: '内容参考与种草信息', status: '已接入' }
  ];

  const policies = [
    { label: '允许自动沉淀 Workflow', value: '开启' },
    { label: '允许自动沉淀 Skill', value: '开启' },
    { label: '允许发布到市场', value: '手动确认' }
  ];

  const systemParams = [
    { label: '默认执行模式', value: '优先复用已有能力' },
    { label: '后台运行上限', value: '5 个任务' }
  ];

  return (
    <div className="settings-content">
      <div className="settings-header">
        <h2>配置</h2>
        <span>前端 UI 原型展示</span>
      </div>

      <div className="settings-grid">
        <section className="settings-card">
          <h3>数据源配置</h3>
          <p>当前已接入的数据源与能力状态</p>
          {dataSources.map((item) => (
            <div key={item.label} className="settings-row">
              <div>
                <div className="settings-title">{item.label}</div>
                <div className="settings-subtitle">{item.desc}</div>
              </div>
              <div className="settings-tag connected">{item.status}</div>
            </div>
          ))}
        </section>

        <section className="settings-card">
          <h3>能力沉淀策略</h3>
          <div className="settings-group">
            {policies.map((item) => (
              <div key={item.label} className="settings-row-light">
                <span>{item.label}</span>
                <span>{item.value}</span>
              </div>
            ))}
          </div>
        </section>

        <section className="settings-card settings-system">
          <h3>系统参数</h3>
          <div className="settings-group">
            {systemParams.map((item) => (
              <div key={item.label} className="settings-row-light">
                <span>{item.label}</span>
                <span>{item.value}</span>
              </div>
            ))}
          </div>
        </section>
      </div>
    </div>
  );
};

export default SettingsPage;
