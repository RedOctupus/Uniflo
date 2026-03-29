import { useEffect, useMemo, useRef, useState } from "react";
import { sendChatMessageStream } from "../../services/api";
import type { ChatMessage, StreamHandler } from "../../types/chat";
import CapabilityInfo from "./CapabilityInfo";
import ChatBubble from "./ChatBubble";
import ChatInput from "./ChatInput";
import PlanCard from "./PlanCard";
import "./DialogPage.css";

const SESSION_STORAGE_KEY = "openuniflo_chat_session_id";

export default function DialogPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: "boot",
      content: "你好，请告诉我你的需求，我会通过当前整合后的 UniFlo chat 主链来处理。",
      isUser: false,
      timestamp: new Date(),
    },
  ]);
  const [activeStreams, setActiveStreams] = useState(0);
  const [sessionId, setSessionId] = useState<string | undefined>();
  const [isWaitingForInput, setIsWaitingForInput] = useState(false);
  const cancelStreamsRef = useRef<Map<string, () => void>>(new Map());
  const messagesRef = useRef<HTMLDivElement | null>(null);

  const hasActiveStreams = activeStreams > 0;

  useEffect(() => {
    const node = messagesRef.current;
    if (node) {
      node.scrollTop = node.scrollHeight;
    }
  }, [messages]);

  useEffect(() => () => cancelAllStreams(), []);

  useEffect(() => {
    const stored = window.localStorage.getItem(SESSION_STORAGE_KEY);
    if (stored) {
      setSessionId(stored);
    }
  }, []);

  useEffect(() => {
    if (sessionId) {
      window.localStorage.setItem(SESSION_STORAGE_KEY, sessionId);
    }
  }, [sessionId]);

  const latestTaskId = useMemo(() => {
    const lastUser = [...messages].reverse().find((message) => message.isUser);
    return lastUser ? `TASK-${lastUser.id}` : "TASK-LOCAL";
  }, [messages]);

  function createStreamHandler(userMessageId: string): StreamHandler {
    const aiMessageId = `ai-stream-${userMessageId}`;

    return {
      onStart: (event) => {
        if (event.session_id) {
          setSessionId(event.session_id);
        }
        setMessages((prev) => [
          ...prev,
          {
            id: aiMessageId,
            content: "正在处理您的请求...",
            isUser: false,
            timestamp: new Date(),
          },
        ]);
        setActiveStreams((value) => value + 1);
      },
      onResponse: (event) => {
        setMessages((prev) =>
          prev.map((message) => {
            if (message.id !== aiMessageId) {
              return message;
            }
            const current = message.content === "正在处理您的请求..." ? "" : message.content;
            const next = current && !current.includes(event.content) ? `${current}\n\n${event.content}` : event.content;
            return {
              ...message,
              content: next,
              timestamp: new Date(event.timestamp || Date.now()),
            };
          }),
        );
      },
      onRequiresInput: (event) => {
        setIsWaitingForInput(true);
        setMessages((prev) => [
          ...prev,
          {
            id: `prompt-${Date.now()}`,
            content: event.content || "请提供更多信息以继续...",
            isUser: false,
            timestamp: new Date(),
          },
        ]);
      },
      onComplete: (event) => {
        setActiveStreams((value) => Math.max(0, value - 1));
        setIsWaitingForInput(false);
        cancelStreamsRef.current.delete(userMessageId);
        if (event.content) {
          setMessages((prev) =>
            prev.map((message) =>
              message.id === aiMessageId ? { ...message, content: event.content } : message,
            ),
          );
        }
      },
      onError: (event) => {
        setMessages((prev) => [
          ...prev,
          {
            id: `error-${Date.now()}`,
            content: `错误: ${event.content}`,
            isUser: false,
            timestamp: new Date(),
          },
        ]);
        setActiveStreams((value) => Math.max(0, value - 1));
        setIsWaitingForInput(false);
        cancelStreamsRef.current.delete(userMessageId);
      },
    };
  }

  function handleSendMessage(content: string) {
    const userMessageId = Date.now().toString();
    setMessages((prev) => [
      ...prev,
      {
        id: userMessageId,
        content,
        isUser: true,
        timestamp: new Date(),
        status: "sent",
      },
    ]);
    const cancel = sendChatMessageStream(content, sessionId, createStreamHandler(userMessageId));
    cancelStreamsRef.current.set(userMessageId, cancel);
  }

  function cancelAllStreams() {
    cancelStreamsRef.current.forEach((cancel) => cancel());
    cancelStreamsRef.current.clear();
    setActiveStreams(0);
    setIsWaitingForInput(false);
  }

  return (
    <div className="dialog-page-container">
      <CapabilityInfo capability="UniFlo Chat" taskId={latestTaskId} mode={hasActiveStreams ? "执行中" : "就绪"} />

      <div className="dialog-messages" ref={messagesRef}>
        {messages.map((message) => (
          <ChatBubble key={message.id} isUser={message.isUser} content={message.content} />
        ))}
        {hasActiveStreams ? (
          <div className="loading-indicator">
            <div className="loading-dots">
              <span />
              <span />
              <span />
            </div>
            <span className="loading-text">AI 正在处理 {activeStreams} 个请求...</span>
          </div>
        ) : null}
      </div>

      {!hasActiveStreams ? <PlanCard /> : null}

      <ChatInput
        onSendMessage={handleSendMessage}
        onCancel={cancelAllStreams}
        disabled={false}
        isStreaming={hasActiveStreams}
        isWaitingForInput={isWaitingForInput}
        showCancelButton
      />
    </div>
  );
}
