import { useState } from "react";
import "./ChatInput.css";

interface Props {
  onSendMessage: (content: string) => void;
  onCancel?: () => void;
  disabled?: boolean;
  placeholder?: string;
  isStreaming?: boolean;
  isWaitingForInput?: boolean;
  showCancelButton?: boolean;
}

export default function ChatInput({
  onSendMessage,
  onCancel,
  disabled = false,
  placeholder = "请输入你的需求...",
  isStreaming = false,
  isWaitingForInput = false,
  showCancelButton = false,
}: Props) {
  const [inputValue, setInputValue] = useState("");

  function handleSend() {
    const trimmed = inputValue.trim();
    if (!trimmed || disabled) {
      return;
    }
    onSendMessage(trimmed);
    setInputValue("");
  }

  return (
    <div className="chat-input-container">
      <div className="input-wrapper">
        <input
          type="text"
          className={`chat-input ${isWaitingForInput ? "waiting-input" : ""}`}
          value={inputValue}
          placeholder={isWaitingForInput ? "请提供更多信息以继续..." : placeholder}
          disabled={disabled}
          onChange={(event) => setInputValue(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              handleSend();
            }
          }}
        />
        {showCancelButton && isStreaming ? (
          <button className="cancel-btn" type="button" onClick={onCancel}>
            取消全部
          </button>
        ) : null}
        <button
          className={`send-btn ${!inputValue.trim() || disabled ? "disabled" : ""}`}
          type="button"
          disabled={!inputValue.trim() || disabled}
          onClick={handleSend}
        >
          {isStreaming ? "继续发送" : "发送"}
        </button>
      </div>

      {isWaitingForInput ? (
        <div className="waiting-input-hint">
          <span className="hint-icon">💡</span>
          <span className="hint-text">AI 正在等待更多输入以继续执行</span>
        </div>
      ) : null}

      {isStreaming ? (
        <div className="streaming-status">
          <div className="streaming-indicator">
            <div className="streaming-dot" />
            <div className="streaming-dot" />
            <div className="streaming-dot" />
          </div>
          <span className="streaming-text">正在接收流式响应</span>
        </div>
      ) : null}
    </div>
  );
}
