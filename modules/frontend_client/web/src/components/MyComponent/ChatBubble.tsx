import React from 'react';
import { MarkdownRenderer } from './MarkdownRenderer';
import { ActionToolbar } from './ActionToolbar';
import "./ChatBubble.css";

interface Props {
  isUser: boolean;
  content: string;
  thinking?: string[];
  isTyping?: boolean;
  id?: string;
}

export default function ChatBubble({ isUser, content, thinking, isTyping, id = `msg-${Date.now()}` }: Props) {
  // 清洗不可见字符与冗余控制台包裹格式
  const cleanContent = content
    .replace(/^\{'observation': "/, '')
    .replace(/", 'success': True\}$/, '')
    .replace(/\\n/g, '\n')
    .replace(/[\u200B-\u200D\uFEFF]/g, '');

  return (
    <div className={`chat-bubble-container ${isUser ? "user" : "ai"}`} id={id}>
      <div className="chat-bubble-wrapper">
        {thinking && thinking.length > 0 && (
          <div className="thinking-process">
            <div className="thinking-header">
              <span className="thinking-indicator">
                {isTyping && <span className="thinking-indicator-ping"></span>}
                <span className="thinking-indicator-dot"></span>
              </span>
              AI 思考过程
            </div>
            <ul className="thinking-steps">
              {thinking.map((step, idx) => (
                <li key={idx} className="thinking-step">
                  {step}
                </li>
              ))}
            </ul>
          </div>
        )}
        {(content || isTyping) && (
          <div className={`chat-bubble ${isUser ? "user" : "ai"}`}>
            {isUser ? (
              content || (isTyping ? <span className="typing-dots"><span></span><span></span><span></span></span> : null)
            ) : (
              <>
                <MarkdownRenderer content={cleanContent} />
                {!isTyping && <ActionToolbar content={cleanContent} messageId={id} />}
              </>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
