import React from 'react';
import './ChatBubble.css';

interface Props {
  isUser: boolean;
  content: string;
}

const ChatBubble: React.FC<Props> = ({ isUser, content }) => {
  return (
    <div className={`chat-bubble ${isUser ? 'user' : 'ai'}`}>
      {content}
    </div>
  );
};

export default ChatBubble;