import { useEffect, useMemo, useRef, useState } from "react";
import { sendChatMessageStream, saveSecondLevelSkill, getChatHistory, listChatSessions, ChatSession } from "../../services/api";
import type { ChatMessage, StreamHandler } from "../../types/chat";
import ChatBubble from "./ChatBubble";
import ChatInput from "./ChatInput";
import { useFeedback } from "./FeedbackContext";
import "./DialogPage.css";

const SESSION_STORAGE_KEY = "openuniflo_chat_session_id";
const CHAT_STATE_KEY = "openuniflo_chat_state";

// Use a module-level variable to store active stream cancellations so they persist across unmounts
const globalCancelStreamsRef = new Map<string, () => void>();

function SessionItem({ session, sessionId, loadSession, isSwitching }: { session: ChatSession, sessionId?: string, loadSession: (sid: string) => void, isSwitching: boolean }) {
  const isSelected = sessionId === session.session_id;
  return (
    <div
      role="button"
      onClick={() => loadSession(session.session_id)}
      style={{
        padding: '10px 12px',
        margin: '4px 0',
        borderRadius: '6px',
        cursor: isSwitching ? 'not-allowed' : 'pointer',
        background: isSelected ? '#e2e8f0' : 'transparent',
        color: isSelected ? '#0f172a' : '#475569',
        transition: 'background 0.2s',
        textAlign: 'left',
        opacity: isSwitching && !isSelected ? 0.6 : 1
      }}
      className="session-item"
    >
      <div style={{ fontSize: '14px', fontWeight: isSelected ? 500 : 'normal', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
        {session.last_message_summary || '新对话'}
      </div>
      <div style={{ fontSize: '12px', color: '#94a3b8', marginTop: '4px' }}>
        {new Date(session.updated_at).toLocaleString()}
      </div>
    </div>
  );
}

export default function DialogPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [activeStreams, setActiveStreams] = useState(0);
  const [sessionId, setSessionId] = useState<string | undefined>();
  const [isWaitingForInput, setIsWaitingForInput] = useState(false);
  const [isSwitching, setIsSwitching] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);

  const [showSavePrompt, setShowSavePrompt] = useState(false);
  const [currentRunId, setCurrentRunId] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [saveSuccess, setSaveSuccess] = useState(false);

  const [sessions, setSessions] = useState<ChatSession[]>([]);

  const { showToast } = useFeedback();
  const hasActiveStreams = activeStreams > 0;

  const isInitialized = useRef(false);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  const fetchSessions = async () => {
    try {
      const list = await listChatSessions();
      setSessions(list);
    } catch (err) {
      console.error("获取会话列表失败:", err);
    }
  };

  const upsertSession = (nextSession: ChatSession) => {
    setSessions((prev) => {
      const filtered = prev.filter((item) => item.session_id !== nextSession.session_id);
      return [nextSession, ...filtered];
    });
  };

  useEffect(() => {
    fetchSessions();
  }, []);

  const loadSession = async (sid: string) => {
    if (isSwitching) return;
    if (sid === sessionId) return;

    cancelAllStreams();
    setIsSwitching(true);

    try {
      const history = await getChatHistory(sid);
      let mappedMessages: ChatMessage[] = [];
      if (history && history.length > 0) {
        mappedMessages = history.map((msg: any, index: number) => ({
          id: msg.id ? `hist-${msg.id}` : `hist-idx-${index}`,
          content: msg.content || "",
          isUser: msg.role === "user",
          timestamp: new Date(msg.created_at || Date.now()),
          status: msg.status === "error" ? "error" : "sent",
          thinking: msg.metadata?.thinking || [],
          execution: msg.metadata?.execution || [],
          runId: msg.metadata?.runId || undefined,
          completed: true,
        }));
      }

      // Atomic commit
      setSessionId(sid);
      setMessages(mappedMessages);
      setShowSavePrompt(false);
      setCurrentRunId(null);
      setSaveSuccess(false);
      setIsWaitingForInput(false);
      window.localStorage.setItem(SESSION_STORAGE_KEY, sid);

    } catch (err) {
      console.error("获取历史记录失败:", err);
      showToast("获取会话历史失败", "error");
    } finally {
      setIsSwitching(false);
      fetchSessions();
    }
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
            // DO NOT return here, we must sync with the backend truth
          }
        } catch (e) {
          console.error("Failed to parse stored chat state:", e);
        }
      }

      // Fetch chat history to sync with backend
      getChatHistory(storedSession)
        .then((history) => {
          if (history && history.length > 0) {
            const mappedMessages: ChatMessage[] = history.map((msg: any, index: number) => ({
              id: msg.id ? `hist-${msg.id}` : `hist-idx-${index}`,
              content: msg.content || "",
              isUser: msg.role === "user",
              timestamp: new Date(msg.created_at || Date.now()),
              status: msg.status === "error" ? "error" : "sent",
              // We try to recover thinking steps from metadata if available (for future compatibility)
              thinking: msg.metadata?.thinking || [],
              execution: msg.metadata?.execution || [],
              runId: msg.metadata?.runId || undefined,
              completed: true,
            }));

            setMessages(prev => {
              if (globalCancelStreamsRef.size === 0) {
                // If there are no active streams locally, backend history is the absolute truth
                return mappedMessages;
              }

              // If there are active streams locally, we merge backend history with local active messages
              const activeIds = new Set(globalCancelStreamsRef.keys());
              const activeMsgs = prev.filter(m =>
                activeIds.has(m.id) ||
                (m.id.startsWith('ai-stream-') && activeIds.has(m.id.replace('ai-stream-', ''))) ||
                m.id.startsWith('prompt-') ||
                m.id.startsWith('error-')
              );

              // Remove from mappedMessages any message that matches the content of an active user message
              // to prevent duplicating the user message which might already be saved in DB
              const activeUserContents = new Set(
                activeMsgs.filter(m => m.isUser).map(m => m.content.trim())
              );

              const filteredHistory = mappedMessages.filter(m =>
                !(m.isUser && activeUserContents.has(m.content.trim()))
              );

              return [...filteredHistory, ...activeMsgs];
            });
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
    if (isInitialized.current && sessionId && !isSwitching) {
      const stateToSave = {
        messages,
        showSavePrompt,
        currentRunId,
        saveSuccess
      };
      window.sessionStorage.setItem(`${CHAT_STATE_KEY}_${sessionId}`, JSON.stringify(stateToSave));
    }
  }, [sessionId, messages, showSavePrompt, currentRunId, saveSuccess, isSwitching]);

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

  function createStreamHandler(userMessageId: string, userPrompt: string): StreamHandler {
    const aiMessageId = `ai-stream-${userMessageId}`;

    return {
      onStart: (event) => {
        if (event.session_id) {
          setSessionId(event.session_id);
          upsertSession({
            session_id: event.session_id,
            status: "running",
            updated_at: event.timestamp || new Date().toISOString(),
            last_message_summary: userPrompt.slice(0, 100),
            last_message_role: "user",
          });
          fetchSessions();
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
              execution: [],
              runId: event.session_id,
              completed: false,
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
      onStatus: (event) => {
        globalUpdate('setMessages', (prev: ChatMessage[]) =>
          prev.map((message) => {
            if (message.id !== aiMessageId) return message;
            return {
              ...message,
              execution: [
                ...(message.execution || []),
                {
                  step: event.step,
                  status: event.content,
                  tools: event.tools || (event.tool ? [event.tool] : []),
                },
              ],
            };
          })
        );
      },
      onRequiresInput: (event) => {
        globalUpdate('setActiveStreams', (value: number) => Math.max(0, value - 1));
        globalUpdate('setIsWaitingForInput', true);
        globalCancelStreamsRef.delete(userMessageId);

        let finalRunId = event.session_id || null;

        globalUpdate('setMessages', (prev: ChatMessage[]) => {
          const updated = prev.map((message) => {
            if (message.id === aiMessageId) {
              if (!finalRunId && message.runId) {
                finalRunId = message.runId;
              }
              return {
                ...message,
                completed: true,
              };
            }
            return message;
          });

          return [
            ...updated,
            {
              id: `prompt-${Date.now()}`,
              content: event.content || "请提供更多信息以继续...",
              isUser: false,
              timestamp: new Date(),
              completed: true,
            },
          ];
        });

        fetchSessions();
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
              return {
                ...message,
                content: event.content || message.content,
                completed: true,
              };
            }
            return message;
          })
        );

        if (finalRunId) {
          globalUpdate('setCurrentRunId', finalRunId);
          globalUpdate('setShowSavePrompt', true);
        }

        fetchSessions();
      },
      onError: (event) => {
        globalUpdate('setMessages', (prev: ChatMessage[]) =>
          prev.map((message) => (
            message.id === aiMessageId ? { ...message, completed: true } : message
          ))
        );
        globalUpdate('setMessages', (prev: ChatMessage[]) => [
          ...prev,
          {
            id: `error-${Date.now()}`,
            content: `错误: ${event.content}`,
            isUser: false,
            timestamp: new Date(),
            completed: true,
          },
        ]);
        globalUpdate('setActiveStreams', (value: number) => Math.max(0, value - 1));
        globalUpdate('setIsWaitingForInput', false);
        globalCancelStreamsRef.delete(userMessageId);

        fetchSessions();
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
      completed: true,
    };

    // We update messages immediately so it shows up
    setMessages((prev) => [...prev, userMsg]);

    // Set the stream and store it globally
    const cancel = sendChatMessageStream(content, sessionId, createStreamHandler(userMessageId, content));
    globalCancelStreamsRef.set(userMessageId, cancel);
    // Note: setActiveStreams is handled in onStart, but setting it here is safer
    // to instantly show streaming state.
    setActiveStreams(globalCancelStreamsRef.size);
  }

  function cancelAllStreams() {
    globalCancelStreamsRef.forEach((cancel) => cancel());
    globalCancelStreamsRef.clear();
    if (sessionId) {
      upsertSession({
        session_id: sessionId,
        status: "active",
        updated_at: new Date().toISOString(),
        last_message_summary: sessions.find((item) => item.session_id === sessionId)?.last_message_summary,
        last_message_role: sessions.find((item) => item.session_id === sessionId)?.last_message_role,
      });
    }
    setMessages((prev) =>
      prev.map((message) =>
        message.isUser || message.completed !== false
          ? message
          : {
            ...message,
            completed: true,
            execution: [
              ...(message.execution || []),
              { status: "执行已取消，可重新发起或稍后回到该会话继续查看。", tools: [] },
            ],
          }
      )
    );
    setActiveStreams(0);
    setIsWaitingForInput(false);
    fetchSessions();
  }

  function handleNewChat() {
    if (isSwitching) return;
    if (!sessionId && messages.length === 0) return; // already in new chat

    cancelAllStreams();

    window.localStorage.removeItem(SESSION_STORAGE_KEY);

    setSessionId(undefined);
    setMessages([]);
    setShowSavePrompt(false);
    setCurrentRunId(null);
    setSaveSuccess(false);
    setIsWaitingForInput(false);

    showToast("已开启新对话", "success");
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

  const groupedSessions = useMemo(() => {
    const groups: { [key: string]: ChatSession[] } = {
      'running': [],
      'waiting': [],
      'error': [],
      'recent': []
    };

    sessions.forEach(session => {
      if (session.status === 'running') {
        groups.running.push(session);
      } else if (session.status === 'waiting_input') {
        groups.waiting.push(session);
      } else if (session.status === 'error' || session.status === 'terminated') {
        groups.error.push(session);
      } else {
        groups.recent.push(session);
      }
    });

    return groups;
  }, [sessions]);

  return (
    <div className="page-container" style={{ display: 'flex', flexDirection: 'row', height: '100%' }}>
      <div className="chat-sidebar" style={{ width: '260px', borderRight: '1px solid #e2e8f0', display: 'flex', flexDirection: 'column', background: '#f8fafc' }}>
        <div style={{ padding: '16px', borderBottom: '1px solid #e2e8f0' }}>
          <button
            className="btn btn-primary"
            onClick={handleNewChat}
            disabled={hasActiveStreams || isSwitching}
            style={{ width: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center' }}
          >
            <svg style={{ width: '16px', height: '16px', marginRight: '6px' }} fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" /></svg>
            新对话
          </button>
        </div>
        <div style={{ flex: 1, overflowY: 'auto', padding: '8px' }}>
          {sessions.length === 0 ? (
            <div style={{ padding: '8px', color: '#94a3b8', fontSize: '14px', textAlign: 'center' }}>暂无对话历史</div>
          ) : (
            <>
              {groupedSessions.running.length > 0 && (
                <div className="session-group">
                  <h3 style={{ fontSize: '12px', color: '#3b82f6', margin: '12px 8px 4px', textTransform: 'uppercase' }}>进行中</h3>
                  {groupedSessions.running.map(session => (
                    <SessionItem key={session.session_id} session={session} sessionId={sessionId} loadSession={loadSession} isSwitching={isSwitching} />
                  ))}
                </div>
              )}
              {groupedSessions.waiting.length > 0 && (
                <div className="session-group">
                  <h3 style={{ fontSize: '12px', color: '#f59e0b', margin: '12px 8px 4px', textTransform: 'uppercase' }}>等待回复</h3>
                  {groupedSessions.waiting.map(session => (
                    <SessionItem key={session.session_id} session={session} sessionId={sessionId} loadSession={loadSession} isSwitching={isSwitching} />
                  ))}
                </div>
              )}
              {groupedSessions.recent.length > 0 && (
                <div className="session-group">
                  <h3 style={{ fontSize: '12px', color: '#64748b', margin: '12px 8px 4px', textTransform: 'uppercase' }}>最近会话</h3>
                  {groupedSessions.recent.map(session => (
                    <SessionItem key={session.session_id} session={session} sessionId={sessionId} loadSession={loadSession} isSwitching={isSwitching} />
                  ))}
                </div>
              )}
              {groupedSessions.error.length > 0 && (
                <div className="session-group">
                  <h3 style={{ fontSize: '12px', color: '#ef4444', margin: '12px 8px 4px', textTransform: 'uppercase' }}>异常 / 中断</h3>
                  {groupedSessions.error.map(session => (
                    <SessionItem key={session.session_id} session={session} sessionId={sessionId} loadSession={loadSession} isSwitching={isSwitching} />
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      </div>

      <div className="chat-main" style={{ flex: 1, display: 'flex', flexDirection: 'column', minWidth: 0 }}>
        <div className="page-header" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <div>
            <h2>对话 {sessionId && <span style={{ fontSize: '14px', color: '#64748b', marginLeft: '8px', fontWeight: 'normal' }}>正在继续当前对话...</span>}</h2>
            <p>通过自然语言与智能体交互，自动规划和执行任务。</p>
          </div>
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
                  execution={message.execution}
                  completed={message.completed}
                  isTyping={message.isUser ? false : message.completed === false}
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
                      <div className="save-success-content">
                        <p>🎉 已成功将本次执行逻辑保存为<strong>二级 Skill (应用)</strong>！</p>
                        <p className="save-run-info">来源 Run ID: {currentRunId}</p>
                      </div>
                    ) : (
                      <div className="save-confirm-content">
                        <p>系统已完成您的需求处理。是否将本次交互的执行链路和工具使用逻辑提取并保存为<strong>独立应用</strong>？</p>
                        <ul className="save-benefits-list">
                          <li>✔️ 后续可直接在“我的应用与技能”中复用</li>
                          <li>✔️ 支持在后台作为计划任务运行</li>
                          <li>✔️ 支持作为资产发布到市场</li>
                        </ul>
                        <p className="save-run-info">来源 Run ID: {currentRunId}</p>
                      </div>
                    )}
                  </div>

                  <div className="save-prompt-actions">
                    {!saveSuccess ? (
                      <>
                        <button onClick={handleSaveApp} disabled={isSaving} className="btn btn-primary">
                          {isSaving && <div className="loading-spinner"></div>}
                          {isSaving ? "保存中..." : "保存为应用"}
                        </button>
                        <button onClick={() => setShowSavePrompt(false)} disabled={isSaving} className="btn btn-secondary">
                          继续对话
                        </button>
                      </>
                    ) : (
                      <>
                        <button
                          onClick={() => window.location.href = '#/my-apps'}
                          className="btn btn-primary"
                        >
                          去查看我的应用
                        </button>
                        <button onClick={() => setShowSavePrompt(false)} className="btn btn-secondary">
                          留在当前页继续对话
                        </button>
                      </>
                    )}
                  </div>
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
    </div>
  );
}
