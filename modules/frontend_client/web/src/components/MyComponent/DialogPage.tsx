import { useEffect, useMemo, useRef, useState } from "react";
import { sendChatMessageStream, saveSecondLevelSkill, getChatHistory } from "../../services/api";
import type { ChatMessage, StreamHandler } from "../../types/chat";
import ChatBubble from "./ChatBubble";
import ChatInput from "./ChatInput";
import { useFeedback } from "./FeedbackContext";
import "./DialogPage.css";

const SESSION_STORAGE_KEY = "openuniflo_chat_session_id";
const CHAT_STATE_KEY = "openuniflo_chat_state";

// Use a module-level variable to store active stream cancellations so they persist across unmounts
const globalCancelStreamsRef = new Map<string, () => void>();

export default function DialogPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [activeStreams, setActiveStreams] = useState(0);
  const [sessionId, setSessionId] = useState<string | undefined>();
  const [isWaitingForInput, setIsWaitingForInput] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);

  const [showSavePrompt, setShowSavePrompt] = useState(false);
  const [currentRunId, setCurrentRunId] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [saveSuccess, setSaveSuccess] = useState(false);

  const { showToast } = useFeedback();
  const hasActiveStreams = activeStreams > 0;

  const isInitialized = useRef(false);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, showSavePrompt]);

  useEffect(() => {
    // Only cancel streams on explicit unmount if we really want to interrupt them.
    // To allow background processing while navigating to other pages, 
    // we SHOULD NOT cancel streams when DialogPage unmounts.
    // return () => cancelAllStreams();
  }, []);

  useEffect(() => {
    const storedSession = window.localStorage.getItem(SESSION_STORAGE_KEY);
    if (storedSession) {
      setSessionId(storedSession);
      
      const storedStateStr = window.sessionStorage.getItem(`${CHAT_STATE_KEY}_${storedSession}`);
      if (storedStateStr) {
        try {
          const parsed = JSON.parse(storedStateStr);
          if (parsed.messages && parsed.messages.length > 0) {
            const restoredMessages = parsed.messages.map((m: any) => ({
              ...m,
              timestamp: new Date(m.timestamp)
            }));
            setMessages(restoredMessages);
            setShowSavePrompt(parsed.showSavePrompt || false);
            setCurrentRunId(parsed.currentRunId || null);
            setSaveSuccess(parsed.saveSuccess || false);
            // Recover active streams count from global state map
            setActiveStreams(globalCancelStreamsRef.size);
            isInitialized.current = true;
            return;
          }
        } catch (e) {
          console.error("Failed to parse stored chat state:", e);
        }
      }

      // Fetch chat history
      getChatHistory(storedSession)
        .then((history) => {
          if (history && history.length > 0) {
            const mappedMessages: ChatMessage[] = history.map((msg: any) => ({
              id: `hist-${msg.id || Date.now()}-${Math.random()}`,
              content: msg.content || "",
              isUser: msg.role === "user",
              timestamp: new Date(msg.created_at || Date.now()),
              status: msg.status === "error" ? "error" : "sent",
              // We try to recover thinking steps from metadata if available (for future compatibility)
              thinking: msg.metadata?.thinking || [],
              runId: msg.metadata?.runId || undefined,
            }));
            setMessages(mappedMessages);
          }
        })
        .catch((err) => {
          console.error("获取历史记录失败:", err);
        })
        .finally(() => {
          isInitialized.current = true;
        });
    } else {
      isInitialized.current = true;
    }
  }, []);

  useEffect(() => {
    if (sessionId) {
      window.localStorage.setItem(SESSION_STORAGE_KEY, sessionId);
    }
  }, [sessionId]);

  useEffect(() => {
    if (isInitialized.current && sessionId) {
      const stateToSave = {
        messages,
        showSavePrompt,
        currentRunId,
        saveSuccess
      };
      window.sessionStorage.setItem(`${CHAT_STATE_KEY}_${sessionId}`, JSON.stringify(stateToSave));
    }
  }, [sessionId, messages, showSavePrompt, currentRunId, saveSuccess]);

  // When reconnecting to an ongoing session, we must also re-bind the SSE handlers
  // if they were firing. However, our architecture means the original closures captured
  // the old state setter. To fix this, we can use a ref for the latest messages.
  const latestMessages = useRef(messages);
  useEffect(() => {
    latestMessages.current = messages;
  }, [messages]);

  // Expose a global hook for active streams to update the *current* component instance
  useEffect(() => {
    // This connects the globally running streams to the newly mounted component
    (window as any)._updateDialogState = (action: string, payload: any) => {
      if (action === 'setMessages') {
        if (typeof payload === 'function') {
          setMessages((prev) => {
            const next = payload(latestMessages.current);
            latestMessages.current = next;
            return next;
          });
        } else {
          setMessages(payload);
          latestMessages.current = payload;
        }
      } else if (action === 'setActiveStreams') {
        setActiveStreams((prev) => {
          return typeof payload === 'function' ? payload(prev) : payload;
        });
      } else if (action === 'setShowSavePrompt') {
        setShowSavePrompt((prev) => {
          return typeof payload === 'function' ? payload(prev) : payload;
        });
      } else if (action === 'setCurrentRunId') {
        setCurrentRunId((prev) => {
          return typeof payload === 'function' ? payload(prev) : payload;
        });
      } else if (action === 'setIsWaitingForInput') {
        setIsWaitingForInput((prev) => {
          return typeof payload === 'function' ? payload(prev) : payload;
        });
      } else if (action === 'setSaveSuccess') {
        setSaveSuccess((prev) => {
          return typeof payload === 'function' ? payload(prev) : payload;
        });
      }
    };
    return () => {
      delete (window as any)._updateDialogState;
    };
  }, []);

  function globalUpdate(action: string, payload: any) {
    if ((window as any)._updateDialogState) {
      (window as any)._updateDialogState(action, payload);
    }
  }

  function createStreamHandler(userMessageId: string): StreamHandler {
    const aiMessageId = `ai-stream-${userMessageId}`;

    return {
      onStart: (event) => {
        if (event.session_id) {
          setSessionId(event.session_id);
        }
        globalUpdate('setMessages', (prev: ChatMessage[]) => {
          if (prev.some(m => m.id === aiMessageId)) return prev;
          return [
            ...prev,
            {
              id: aiMessageId,
              content: "",
              isUser: false,
              timestamp: new Date(),
              thinking: [],
              runId: event.session_id,
            },
          ];
        });
        globalUpdate('setActiveStreams', (value: number) => value + 1);
        globalUpdate('setShowSavePrompt', false);
        globalUpdate('setSaveSuccess', false);
        globalUpdate('setCurrentRunId', null);
      },
      onThinking: (event) => {
        globalUpdate('setMessages', (prev: ChatMessage[]) =>
          prev.map((message) => {
            if (message.id !== aiMessageId) return message;
            return {
              ...message,
              thinking: [...(message.thinking || []), event.content],
            };
          })
        );
      },
      onResponse: (event) => {
        console.debug("Intermediate response:", event.content);
      },
      onRequiresInput: (event) => {
        globalUpdate('setIsWaitingForInput', true);
        globalUpdate('setMessages', (prev: ChatMessage[]) => [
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
        globalUpdate('setActiveStreams', (value: number) => Math.max(0, value - 1));
        globalUpdate('setIsWaitingForInput', false);
        globalCancelStreamsRef.delete(userMessageId);
        
        let finalRunId = event.session_id || null;

        globalUpdate('setMessages', (prev: ChatMessage[]) =>
          prev.map((message) => {
            if (message.id === aiMessageId) {
              if (!finalRunId && message.runId) {
                finalRunId = message.runId;
              }
              return { ...message, content: event.content || message.content };
            }
            return message;
          })
        );

        if (finalRunId) {
          globalUpdate('setCurrentRunId', finalRunId);
          globalUpdate('setShowSavePrompt', true);
        }
      },
      onError: (event) => {
        globalUpdate('setMessages', (prev: ChatMessage[]) => [
          ...prev,
          {
            id: `error-${Date.now()}`,
            content: `错误: ${event.content}`,
            isUser: false,
            timestamp: new Date(),
          },
        ]);
        globalUpdate('setActiveStreams', (value: number) => Math.max(0, value - 1));
        globalUpdate('setIsWaitingForInput', false);
        globalCancelStreamsRef.delete(userMessageId);
      },
    };
  }

  function handleSendMessage(content: string) {
    const userMessageId = Date.now().toString();
    const userMsg: ChatMessage = {
      id: userMessageId,
      content,
      isUser: true,
      timestamp: new Date(),
      status: "sent",
    };
    
    // We update messages immediately so it shows up
    setMessages((prev) => [...prev, userMsg]);
    
    // Set the stream and store it globally
    const cancel = sendChatMessageStream(content, sessionId, createStreamHandler(userMessageId));
    globalCancelStreamsRef.set(userMessageId, cancel);
    // Note: setActiveStreams is handled in onStart, but setting it here is safer 
    // to instantly show streaming state.
    setActiveStreams(globalCancelStreamsRef.size);
  }

  function cancelAllStreams() {
    globalCancelStreamsRef.forEach((cancel) => cancel());
    globalCancelStreamsRef.clear();
    setActiveStreams(0);
    setIsWaitingForInput(false);
  }

  async function handleSaveApp() {
    if (!currentRunId || isSaving) return;
    setIsSaving(true);
    try {
      await saveSecondLevelSkill(
        currentRunId,
        `智能应用 ${new Date().toLocaleString()}`,
        "通过对话交互生成的自定义智能应用"
      );
      setSaveSuccess(true);
      showToast("保存为应用成功", "success");
    } catch (err) {
      console.error("保存失败:", err);
      showToast("保存失败，请检查网络或重试", "error");
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <div className="page-container">
      <div className="page-header">
        <h2>对话</h2>
        <p>通过自然语言与智能体交互，自动规划和执行任务。</p>
      </div>
      
      <div className="page-content" style={{ display: 'flex', flexDirection: 'column', height: '100%', overflow: 'hidden' }}>
        <div className="dialog-messages" style={{ flex: 1, overflowY: 'auto', padding: '0 20px', display: 'flex', flexDirection: 'column' }}>
          {messages.length === 0 ? (
            <div className="empty-state" style={{ margin: 'auto', border: 'none', background: 'transparent' }}>
              <svg style={{ width: '48px', height: '48px', marginBottom: '16px', color: '#94a3b8' }} fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
              </svg>
              <p>开始一个新的对话吧，例如：“帮我规划一个旅行方案”</p>
            </div>
          ) : (
            messages.map((message) => (
              <ChatBubble 
                key={message.id} 
                isUser={message.isUser} 
                content={message.content}
                thinking={message.thinking}
                isTyping={hasActiveStreams && message.id.startsWith("ai-stream-") && !message.content}
              />
            ))
          )}
          
          {showSavePrompt && (
            <div className="save-prompt-container">
              <div className="save-prompt-card">
                <div className="save-prompt-header">
                  <svg className="save-prompt-icon" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" /></svg>
                  任务执行完成
                </div>
                <div className="save-prompt-body">
                  {saveSuccess ? (
                    <p>已成功将本次执行逻辑保存为应用！您可以在<strong>“我的应用与技能”</strong>中查看和管理。</p>
                  ) : (
                    <p>系统已完成您的需求处理。是否将本次交互的逻辑提取并保存为独立应用，以便后续复用？</p>
                  )}
                </div>
                {!saveSuccess && (
                  <div className="save-prompt-actions">
                    <button onClick={handleSaveApp} disabled={isSaving} className="btn btn-primary">
                      {isSaving && <div className="loading-spinner"></div>}
                      {isSaving ? "保存中..." : "保存为应用"}
                    </button>
                    <button onClick={() => setShowSavePrompt(false)} disabled={isSaving} className="btn btn-secondary">
                      稍后再说
                    </button>
                  </div>
                )}
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        <div className="dialog-input-area" style={{ padding: '20px', background: 'transparent' }}>
          <ChatInput
            onSendMessage={handleSendMessage}
            onCancel={cancelAllStreams}
            disabled={false}
            isStreaming={hasActiveStreams}
            isWaitingForInput={isWaitingForInput}
            showCancelButton
          />
        </div>
      </div>
    </div>
  );
}
