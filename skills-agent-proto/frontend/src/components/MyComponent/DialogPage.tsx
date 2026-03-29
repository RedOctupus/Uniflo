import React, { useState, useEffect, useRef } from 'react';
import ChatBubble from './ChatBubble';
import CapabilityInfo from './CapabilityInfo';
import PlanCard from './PlanCard';
import ChatInput from './ChatInput';
import { sendChatMessageStream } from '../../services/api';
import { ChatMessage, StreamEvent, StreamHandler } from '../../types/chat';
import './DialogPage.css';

const DialogPage = () => {
  // 消息状态
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: '1',
      content: '你好，请告诉我您的需求，我来为你生成方案...',
      isUser: false,
      timestamp: new Date()
    }
  ]);
  
  // 改为跟踪活动的流式请求数量
  const [activeStreams, setActiveStreams] = useState<number>(0);
  const [sessionId, setSessionId] = useState<string | undefined>();
  const [isWaitingForInput, setIsWaitingForInput] = useState(false);
  
  // 使用Map来管理多个取消函数，key为消息ID
  const cancelStreamsRef = useRef<Map<string, () => void>>(new Map());

  // 为每个用户消息创建独立的流式事件处理器
  const createStreamHandler = (userMessageId: string): StreamHandler => {
    const aiMessageId = `ai-stream-${userMessageId}`;
    
    return {
      onStart: (event) => {
        console.log(`流式响应开始 for ${userMessageId}:`, event);
        // 添加一个初始的AI消息用于累积响应
        const initialMessage: ChatMessage = {
          id: aiMessageId,
          content: '正在处理您的请求...',
          isUser: false,
          timestamp: new Date()
        };
        setMessages(prev => [...prev, initialMessage]);
        setActiveStreams(prev => prev + 1);
      },
      
      onThinking: (event) => {
        console.log(`AI正在思考 for ${userMessageId}:`, event);
      },
      
      onResponse: (event) => {
        console.log(`收到响应 for ${userMessageId}:`, event);
        
        // 更新对应的AI消息
        setMessages(prev => {
          return prev.map(msg => {
            if (msg.id === aiMessageId) {
              const currentContent = msg.content;
              let newContent = event.content;
              
              // 智能累积内容
              if (currentContent === '正在处理您的请求...') {
                newContent = event.content;
              } else if (newContent.trim().length > 0 && !currentContent.includes(newContent)) {
                const needsSeparator = !currentContent.endsWith('\n\n') && 
                                      currentContent.length > 0 && 
                                      newContent.length > 0;
                newContent = needsSeparator ? currentContent + '\n\n' + newContent : currentContent + newContent;
              } else {
                newContent = currentContent;
              }
              
              return {
                ...msg,
                content: newContent,
                timestamp: new Date(event.timestamp || Date.now())
              };
            }
            return msg;
          });
        });
      },
      
      onRequiresInput: (event) => {
        console.log(`需要用户输入 for ${userMessageId}:`, event);
        setIsWaitingForInput(true);
        
        const promptMessage: ChatMessage = {
          id: `prompt-${Date.now()}`,
          content: event.content || '请提供更多信息以继续...',
          isUser: false,
          timestamp: new Date()
        };
        
        setMessages(prev => [...prev, promptMessage]);
      },
      
      onComplete: (event) => {
        console.log(`流式响应完成 for ${userMessageId}:`, event);
        setActiveStreams(prev => prev - 1);
        setIsWaitingForInput(false);
        // 从Map中移除取消函数
        cancelStreamsRef.current.delete(userMessageId);
      },
      
      onError: (event) => {
        console.error(`流式响应错误 for ${userMessageId}:`, event);
        
        const errorMessage: ChatMessage = {
          id: `error-${Date.now()}`,
          content: `错误: ${event.content}`,
          isUser: false,
          timestamp: new Date()
        };
        
        setMessages(prev => [...prev, errorMessage]);
        setActiveStreams(prev => prev - 1);
        setIsWaitingForInput(false);
        cancelStreamsRef.current.delete(userMessageId);
      },
      
      onEvent: (event) => {
        console.log(`收到事件 for ${userMessageId}:`, event.type, event);
      }
    };
  };

  // 处理发送消息
  const handleSendMessage = (content: string) => {
    const userMessageId = Date.now().toString();
    
    // 添加用户消息
    const userMessage: ChatMessage = {
      id: userMessageId,
      content,
      isUser: true,
      timestamp: new Date(),
      status: 'sending'
    };
    
    setMessages(prev => [...prev, userMessage]);
    
    // 为这个用户消息创建独立的流式处理器
    const streamHandler = createStreamHandler(userMessageId);
    
    // 调用流式API
    const cancelStream = sendChatMessageStream(content, sessionId, streamHandler);
    
    // 保存取消函数到Map中
    cancelStreamsRef.current.set(userMessageId, cancelStream);
    
    // 更新用户消息状态为已发送
    setTimeout(() => {
      setMessages(prev => 
        prev.map(msg => 
          msg.id === userMessageId 
            ? { ...msg, status: 'sent' as const }
            : msg
        )
      );
    }, 100);
  };

  // 取消所有活动的流
  const cancelAllStreams = () => {
    let cancelledCount = 0;
    cancelStreamsRef.current.forEach((cancelFn, messageId) => {
      if (cancelFn) {
        cancelFn();
        cancelledCount++;
      }
    });
    
    if (cancelledCount > 0) {
      cancelStreamsRef.current.clear();
      setActiveStreams(0);
      setIsWaitingForInput(false);
      
      // 添加取消消息
      const cancelMessage: ChatMessage = {
        id: `cancel-${Date.now()}`,
        content: `已取消 ${cancelledCount} 个请求`,
        isUser: false,
        timestamp: new Date()
      };
      
      setMessages(prev => [...prev, cancelMessage]);
    }
  };

  // 组件卸载时取消所有流
  useEffect(() => {
    return () => {
      cancelAllStreams();
    };
  }, []);

  // 滚动到最新消息
  useEffect(() => {
    const messagesContainer = document.querySelector('.dialog-messages');
    if (messagesContainer) {
      messagesContainer.scrollTop = messagesContainer.scrollHeight;
    }
  }, [messages]);

  // 计算是否有活动的流
  const hasActiveStreams = activeStreams > 0;

  return (
    <div className="dialog-page-container">
      <div className="dialog-messages">
        {messages.map((message) => (
          <ChatBubble
            key={message.id}
            isUser={message.isUser}
            content={message.content}
          />
        ))}
        
        {/* 如果有活动的流，显示总体的加载指示器 */}
        {hasActiveStreams && (
          <div className="loading-indicator">
            <div className="loading-dots">
              <span></span>
              <span></span>
              <span></span>
            </div>
            <span className="loading-text">
              AI正在处理 {activeStreams} 个请求...
            </span>
          </div>
        )}

        {/* 后边留作样式的模板使用 */}
        {/* <CapabilityInfo
          capability="旅行规划能力"
          taskId="TASK_20260326_001"
          mode="执行模式"
        />

        <PlanCard /> */}
      </div>

      <ChatInput 
        onSendMessage={handleSendMessage}
        onCancel={cancelAllStreams}
        disabled={false} // 不再禁用输入框
        placeholder="请输入您的需求..."
        isStreaming={hasActiveStreams}
        isWaitingForInput={isWaitingForInput}
        showCancelButton={true}
      />
    </div>
  );
};

export default DialogPage;
