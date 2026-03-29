/**
 * API 服务层
 * 封装与后端通信的逻辑
 */

import { ChatRequest, ChatResponse, ApiError, StreamEvent, StreamHandler } from '../types/chat';

const API_BASE_URL = 'http://localhost:8000';

/**
 * 发送聊天消息到后端（流式版本）
 * @param prompt 用户输入的提示
 * @param sessionId 可选的会话ID
 * @param streamHandler 流式事件处理器
 * @returns 取消函数
 */
export function sendChatMessageStream(
  prompt: string, 
  sessionId?: string, 
  streamHandler?: StreamHandler
): () => void {
  const request: ChatRequest = {
    prompt,
    session_id: sessionId,
    stream: true
  };

  const controller = new AbortController();
  const signal = controller.signal;

  console.log('发送流式聊天请求:', { prompt: prompt.substring(0, 50) + '...', sessionId });
  
  // 发送请求并处理流式响应
  fetch(`${API_BASE_URL}/api/chat`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'text/event-stream'
    },
    body: JSON.stringify(request),
    signal
  })
    .then(async (response) => {
      console.log('收到流式响应，状态码:', response.status, '状态文本:', response.statusText);
      
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        console.error('API请求失败:', response.status, errorData);
        throw {
          message: `API请求失败: ${response.status} ${response.statusText}`,
          status: response.status,
          details: errorData
        } as ApiError;
      }

      if (!response.body) {
        console.error('响应体为空');
        throw new Error('响应体为空');
      }

      // 读取流式响应
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      let eventCount = 0;

      console.log('开始读取流式响应...');
      
      try {
        while (true) {
          const { done, value } = await reader.read();
          if (done) {
            console.log('流式响应读取完成');
            break;
          }

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split('\n');
          buffer = lines.pop() || '';

          for (const line of lines) {
            // 跳过空行和注释
            if (line.trim() === '' || line.startsWith(':')) {
              continue;
            }
            
            if (line.startsWith('data: ')) {
              try {
                const eventData = JSON.parse(line.substring(6)) as StreamEvent;
                eventCount++;
                console.log(`收到事件 #${eventCount}:`, eventData.type, '内容长度:', eventData.content?.length);
                
                // 调用对应的事件处理器
                if (streamHandler) {
                  streamHandler.onEvent?.(eventData);
                  
                  switch (eventData.type) {
                    case 'start':
                      streamHandler.onStart?.(eventData);
                      break;
                    case 'thinking':
                      streamHandler.onThinking?.(eventData);
                      break;
                    case 'response':
                      streamHandler.onResponse?.(eventData);
                      break;
                    case 'requires_input':
                      streamHandler.onRequiresInput?.(eventData);
                      break;
                    case 'complete':
                      streamHandler.onComplete?.(eventData);
                      break;
                    case 'error':
                      streamHandler.onError?.(eventData);
                      break;
                  }
                }
              } catch (parseError) {
                console.error('解析SSE事件失败:', parseError, '原始数据:', line);
              }
            } else {
              console.log('收到非data行:', line.substring(0, 100));
            }
          }
        }
        console.log(`总共收到 ${eventCount} 个事件`);
      } finally {
        reader.releaseLock();
      }
    })
    .catch((error) => {
      if (error.name === 'AbortError') {
        console.log('请求已取消');
        return;
      }
      
      console.error('流式请求失败:', error);
      
      // 发送错误事件
      if (streamHandler) {
        const errorEvent: StreamEvent = {
          type: 'error',
          content: error.message || '未知错误',
          timestamp: new Date().toISOString()
        };
        streamHandler.onError?.(errorEvent);
        streamHandler.onEvent?.(errorEvent);
      }
    });

  // 返回取消函数
  return () => controller.abort();
}

/**
 * 发送聊天消息到后端（传统版本，向后兼容）
 * @param prompt 用户输入的提示
 * @param sessionId 可选的会话ID
 * @returns 聊天响应
 */
export async function sendChatMessage(prompt: string, sessionId?: string): Promise<ChatResponse> {
  const request: ChatRequest = {
    prompt,
    session_id: sessionId,
    stream: false
  };

  try {
    const response = await fetch(`${API_BASE_URL}/api/chat`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'application/json'
      },
      body: JSON.stringify(request)
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw {
        message: `API请求失败: ${response.status} ${response.statusText}`,
        status: response.status,
        details: errorData
      } as ApiError;
    }

    const data: ChatResponse = await response.json();
    
    // 向后兼容处理：如果content为空但message有值，使用message
    if (!data.content && data.message) {
      data.content = data.message;
    }
    
    return data;
  } catch (error) {
    if (error instanceof TypeError && error.message.includes('Failed to fetch')) {
      throw {
        message: '无法连接到后端服务器，请确保后端服务正在运行',
        status: 0,
        details: error
      } as ApiError;
    }
    throw error;
  }
}

/**
 * 健康检查
 * @returns 健康状态
 */
export async function checkHealth(): Promise<{ status: string; timestamp: string }> {
  try {
    const response = await fetch(`${API_BASE_URL}/api/health`);
    if (!response.ok) {
      throw new Error(`健康检查失败: ${response.status}`);
    }
    return await response.json();
  } catch (error) {
    throw {
      message: '后端服务不可用',
      status: 0,
      details: error
    } as ApiError;
  }
}

/**
 * 获取API信息
 * @returns API信息
 */
export async function getApiInfo(): Promise<any> {
  try {
    const response = await fetch(`${API_BASE_URL}/`);
    if (!response.ok) {
      throw new Error(`获取API信息失败: ${response.status}`);
    }
    return await response.json();
  } catch (error) {
    throw {
      message: '无法获取API信息',
      status: 0,
      details: error
    } as ApiError;
  }
}

/**
 * 获取代理状态
 * @returns 代理状态
 */
export async function getAgentStatus(): Promise<any> {
  try {
    const response = await fetch(`${API_BASE_URL}/api/status`);
    if (!response.ok) {
      throw new Error(`获取代理状态失败: ${response.status}`);
    }
    return await response.json();
  } catch (error) {
    throw {
      message: '无法获取代理状态',
      status: 0,
      details: error
    } as ApiError;
  }
}