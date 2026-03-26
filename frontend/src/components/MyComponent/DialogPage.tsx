import React from 'react';
import ChatBubble from './ChatBubble';
import CapabilityInfo from './CapabilityInfo';
import PlanCard from './PlanCard';
import ChatInput from './ChatInput';
import './DialogPage.css';

const DialogPage = () => {
  return (
    <div className="dialog-page-container">
      <div className="dialog-messages">
        <ChatBubble
          isUser={false}
          content="你好，请告诉我你的旅行需求，例如：目的地、出行时间、预算、出行人数等，我来为你生成旅行方案。"
        />

        <ChatBubble
          isUser={true}
          content="生成一个北京3天2晚的旅行方案，预算3000元，2个人出行。"
        />

        <CapabilityInfo
          capability="旅行规划能力"
          taskId="TASK_20260326_001"
          mode="执行模式"
        />

        <PlanCard />
      </div>

      <ChatInput />
    </div>
  );
};

export default DialogPage;