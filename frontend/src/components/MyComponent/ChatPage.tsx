import React from 'react';
import Sidebar from './Sidebar';
import MarketPage from './MarketPage';
import DialogPage from './DialogPage';
import WorkflowSkillsPage from './WorkflowSkillsPage';
import BackendRunPage from './BackendRunPage';
import TrackingAuditPage from './TrackingAuditPage';
import SettingsPage from './SettingsPage';
import './ChatPage.css';

const ChatPage = () => {
  const [activeTab, setActiveTab] = React.useState('对话');

  const renderMainContent = () => {
    if (activeTab === '对话') {
      return <DialogPage />;
    }

    if (activeTab === '市场') {
      return <MarketPage />;
    }

    if (activeTab === '工作流与Skills') {
      return <WorkflowSkillsPage />;
    }

    if (activeTab === '后台运行') {
      return <BackendRunPage />;
    }

    if (activeTab === '轨迹与审计') {
      return <TrackingAuditPage />;
    }

    if (activeTab === '设置') {
      return <SettingsPage />;
    }

    return (
      <div className="market-content">
        <h2>{activeTab}</h2>
        <p>该功能正在开发中，敬请期待。</p>
      </div>
    );
  };

  return (
    <div className="chat-page-container">
      {/* 左侧边栏 */}
      <Sidebar activeTab={activeTab} onTabChange={setActiveTab} />

      {/* 右侧主内容 */}
      <div className="chat-main">
        <div className="chat-content">{renderMainContent()}</div>
      </div>
    </div>
  );
};

export default ChatPage;