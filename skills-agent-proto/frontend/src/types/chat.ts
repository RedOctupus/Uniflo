/**
 * 聊天相关类型定义
 * 与后端 API 响应结构对应
 */

// 聊天消息接口
export interface ChatMessage {
  id: string;
  content: string;
  isUser: boolean;
  timestamp: Date;
  status?: 'sending' | 'sent' | 'error';
}

// API 聊天请求
export interface ChatRequest {
  prompt: string;
  session_id?: string;
  stream?: boolean;
  context?: Record<string, any>;
  options?: Record<string, any>;
}

// API 聊天响应（对应后端 ChatResponse 模型）
export interface ChatResponse {
  content: string;                    // 主要响应内容
  status: string;                     // 状态：success, error, processing, need_input等
  metadata?: Record<string, any>;     // 元数据：处理时间、token数等
  session_id?: string;                // 会话ID（用于多轮对话）
  requires_followup: boolean;         // 是否需要后续输入
  error?: string;                     // 错误信息
  
  // 向后兼容字段
  message?: string;
  data?: Record<string, any>;
}

// 流式事件类型
export interface StreamEvent {
  type: 'start' | 'thinking' | 'response' | 'requires_input' | 'complete' | 'error';
  content: string;
  step?: number;
  tool?: string;
  requires_input?: boolean;
  session_id?: string;
  timestamp?: string;
  total_steps?: number;
}

// API 错误响应
export interface ApiError {
  message: string;
  status: number;
  details?: any;
}

// 流式聊天响应处理器
export interface StreamHandler {
  onStart?: (event: StreamEvent) => void;
  onThinking?: (event: StreamEvent) => void;
  onResponse?: (event: StreamEvent) => void;
  onRequiresInput?: (event: StreamEvent) => void;
  onComplete?: (event: StreamEvent) => void;
  onError?: (event: StreamEvent) => void;
  onEvent?: (event: StreamEvent) => void;
}
