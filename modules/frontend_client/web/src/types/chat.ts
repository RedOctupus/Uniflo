export interface ChatExecutionStep {
  step?: number;
  status: string;
  tools?: string[];
}

export interface ChatMessage {
  id: string;
  content: string;
  isUser: boolean;
  timestamp: Date;
  status?: "sending" | "sent" | "error";
  thinking?: string[];
  execution?: ChatExecutionStep[];
  runId?: string;
  task?: any;
  completed?: boolean;
}

export interface ChatRequest {
  prompt: string;
  session_id?: string;
  stream?: boolean;
  context?: Record<string, unknown>;
  options?: Record<string, unknown>;
}

export interface ChatResponse {
  content: string;
  status: string;
  metadata?: Record<string, unknown>;
  session_id?: string | null;
  requires_followup: boolean;
  error?: string | null;
  message?: string;
  data?: Record<string, unknown>;
}

export interface StreamEvent {
  type: "start" | "thinking" | "status" | "requires_input" | "complete" | "error";
  content: string;
  step?: number;
  tool?: string;
  tools?: string[];
  requires_input?: boolean;
  session_id?: string;
  timestamp?: string;
  total_steps?: number;
}

export interface ApiError {
  message: string;
  status: number;
  details?: unknown;
}

export interface StreamHandler {
  onStart?: (event: StreamEvent) => void;
  onThinking?: (event: StreamEvent) => void;
  onStatus?: (event: StreamEvent) => void;
  onRequiresInput?: (event: StreamEvent) => void;
  onComplete?: (event: StreamEvent) => void;
  onError?: (event: StreamEvent) => void;
  onEvent?: (event: StreamEvent) => void;
}

export interface ApiHealthResponse {
  status: string;
  workflow_worker?: string;
  agent_initialized: boolean;
  chat_error?: string | null;
  timestamp: string;
}

export interface AgentStatusResponse {
  status: string;
  agent_initialized: boolean;
  timestamp: string;
  error?: string | null;
}

export interface SkillManifest {
  skill_id: string;
  name: string;
  platform: string;
  category: string;
  version: string;
  status: string;
  workflow_compatible: boolean;
  description?: string;
  output_schema?: string;
}

export interface WorkflowTask {
  task_id: string;
  request: string;
  status: string;
  workflow_id: string;
  created_at: string;
  updated_at: string;
  error: string;
  result_json?: string | null;
}

export interface TraceRecord {
  task_id: string;
  workflow_id: string;
  step_id: string;
  tool_or_skill_id: string;
  input_summary: string;
  output_summary: string;
  status: string;
  started_at: string;
  finished_at: string;
  artifact_path: string;
}
