import React from 'react';
import './ChatInput.css';

const ChatInput = () => {
  return (
    <div className="chat-input-container">
      <input
        type="text"
        placeholder="请输入你的旅行需求..."
        className="chat-input"
      />
      <button className="send-btn">发送</button>
    </div>
  );
};

export default ChatInput;