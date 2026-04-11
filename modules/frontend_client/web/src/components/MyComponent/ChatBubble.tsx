import React from 'react';
import { MarkdownRenderer } from './MarkdownRenderer';
import { ActionToolbar } from './ActionToolbar';
import { ResultTemplateRenderer } from './ResultTemplateRenderer';
import type { ChatExecutionStep } from '../../types/chat';
import "./ChatBubble.css";

interface Props {
  isUser: boolean;
  content: string;
  thinking?: string[];
  execution?: ChatExecutionStep[];
  isTyping?: boolean;
  id?: string;
  completed?: boolean;
}

export default function ChatBubble({
  isUser,
  content,
  thinking,
  execution,
  isTyping,
  id = `msg-${Date.now()}`,
  completed = true,
}: Props) {
  // 清洗不可见字符与冗余控制台包裹格式
  const cleanContent = content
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
        {!isUser && execution && execution.length > 0 && (
          <div className="thinking-process">
            <div className="thinking-header">
              <span className="thinking-indicator">
                {isTyping && <span className="thinking-indicator-ping"></span>}
                <span className="thinking-indicator-dot"></span>
              </span>
              执行过程
            </div>
            <ul className="thinking-steps">
              {execution.map((item, idx) => (
                <li key={`${item.step ?? idx}-${idx}`} className="thinking-step">
                  {item.status}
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
                {!content && isTyping ? (
                  <div className="ai-typing-status" style={{ display: 'flex', alignItems: 'center', color: '#64748b', fontSize: '14px' }}>
                    <span className="typing-dots" style={{ marginRight: '8px' }}><span></span><span></span><span></span></span>
                    正在规划/执行中...
                  </div>
                ) : (
                  <ResultTemplateRenderer content={cleanContent} isTyping={isTyping}>
                    <MarkdownRenderer content={cleanContent} />
                  </ResultTemplateRenderer>
                )}
                {completed && !isTyping && content && <ActionToolbar content={cleanContent} messageId={id} />}
              </>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
