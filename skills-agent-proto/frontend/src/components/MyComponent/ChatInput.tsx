import React, { useState, useEffect } from 'react';
import './ChatInput.css';

interface ChatInputProps {
  onSendMessage: (content: string) => void;
  onCancel?: () => void;
  disabled?: boolean;
  placeholder?: string;
  isStreaming?: boolean;
  isWaitingForInput?: boolean;
  showCancelButton?: boolean;
}

const ChatInput: React.FC<ChatInputProps> = ({ 
  onSendMessage, 
  onCancel,
  disabled = false,
  placeholder = "请输入你的需求...",
  isStreaming = false,
  isWaitingForInput = false,
  showCancelButton = false
}) => {
  const [inputValue, setInputValue] = useState('');

  // 等待输入时更新placeholder
  useEffect(() => {
    if (isWaitingForInput) {
      // 可以在这里设置特殊的placeholder
    }
  }, [isWaitingForInput]);

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setInputValue(e.target.value);
  };

  const handleSend = () => {
    const trimmedValue = inputValue.trim();
    if (trimmedValue && !disabled) {
      onSendMessage(trimmedValue);
      setInputValue('');
    }
  };

  const handleCancel = () => {
    if (onCancel) {
      onCancel();
    }
  };

  const handleKeyPress = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  // 发送按钮只在输入为空或被禁用时禁用
  const isSendDisabled = !inputValue.trim() || disabled;
  const currentPlaceholder = isWaitingForInput 
    ? "请提供更多信息以继续..." 
    : placeholder;

  return (
    <div className="chat-input-container">
      <div className="input-wrapper">
        <input
          type="text"
          placeholder={currentPlaceholder}
          className={`chat-input ${isWaitingForInput ? 'waiting-input' : ''}`}
          value={inputValue}
          onChange={handleInputChange}
          onKeyPress={handleKeyPress}
          disabled={disabled} // 不再受 isStreaming 影响
        />
        
        {showCancelButton && isStreaming && (
          <button 
            className="cancel-btn"
            onClick={handleCancel}
            title="取消所有活动请求"
          >
            取消所有
          </button>
        )}
        
        <button 
          className={`send-btn ${isSendDisabled ? 'disabled' : ''}`}
          onClick={handleSend}
          disabled={isSendDisabled}
        >
          {isStreaming ? '发送（并行）' : '发送'}
        </button>
      </div>
      
      {isWaitingForInput && (
        <div className="waiting-input-hint">
          <span className="hint-icon">💡</span>
          <span className="hint-text">AI正在等待您的输入以继续执行</span>
        </div>
      )}
      
      {isStreaming && (
        <div className="streaming-status">
          <div className="streaming-indicator">
            <div className="streaming-dot"></div>
            <div className="streaming-dot"></div>
            <div className="streaming-dot"></div>
          </div>
          <span className="streaming-text">正在接收流式响应，您可以继续输入...</span>
        </div>
      )}
    </div>
  );
};

export default ChatInput;
