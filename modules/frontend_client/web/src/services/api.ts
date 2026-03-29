import type {
  AgentStatusResponse,
  ApiError,
  ApiHealthResponse,
  ChatRequest,
  ChatResponse,
  SkillManifest,
  StreamEvent,
  StreamHandler,
  TraceRecord,
  WorkflowTask,
} from "../types/chat";

function getApiBase() {
  return (import.meta.env.VITE_API_URL as string | undefined) ?? "http://localhost:8000";
}

async function parseJsonSafe(response: Response) {
  try {
    return await response.json();
  } catch {
    return {};
  }
}

async function handleError(response: Response): Promise<never> {
  const details = await parseJsonSafe(response);
  throw {
    message: `API请求失败: ${response.status} ${response.statusText}`,
    status: response.status,
    details,
  } as ApiError;
}

export function sendChatMessageStream(
  prompt: string,
  sessionId?: string,
  streamHandler?: StreamHandler,
): () => void {
  const request: ChatRequest = {
    prompt,
    session_id: sessionId,
    stream: true,
  };

  const controller = new AbortController();

  fetch(`${getApiBase()}/api/chat`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    },
    body: JSON.stringify(request),
    signal: controller.signal,
  })
    .then(async (response) => {
      if (!response.ok) {
        await handleError(response);
      }
      if (!response.body) {
        throw new Error("响应体为空");
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      try {
        while (true) {
          const { done, value } = await reader.read();
          if (done) {
            break;
          }
          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split("\n");
          buffer = lines.pop() || "";

          for (const line of lines) {
            if (!line.startsWith("data: ")) {
              continue;
            }
            const eventData = JSON.parse(line.slice(6)) as StreamEvent;
            streamHandler?.onEvent?.(eventData);
            if (eventData.type === "start") streamHandler?.onStart?.(eventData);
            if (eventData.type === "thinking") streamHandler?.onThinking?.(eventData);
            if (eventData.type === "response") streamHandler?.onResponse?.(eventData);
            if (eventData.type === "requires_input") streamHandler?.onRequiresInput?.(eventData);
            if (eventData.type === "complete") streamHandler?.onComplete?.(eventData);
            if (eventData.type === "error") streamHandler?.onError?.(eventData);
          }
        }
      } finally {
        reader.releaseLock();
      }
    })
    .catch((error: unknown) => {
      if ((error as { name?: string }).name === "AbortError") {
        return;
      }
      const fallback: StreamEvent = {
        type: "error",
        content: error instanceof Error ? error.message : "未知错误",
        timestamp: new Date().toISOString(),
      };
      streamHandler?.onError?.(fallback);
      streamHandler?.onEvent?.(fallback);
    });

  return () => controller.abort();
}

export async function sendChatMessage(prompt: string, sessionId?: string): Promise<ChatResponse> {
  const request: ChatRequest = {
    prompt,
    session_id: sessionId,
    stream: false,
  };

  const response = await fetch(`${getApiBase()}/api/chat`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
    },
    body: JSON.stringify(request),
  });

  if (!response.ok) {
    await handleError(response);
  }

  return (await response.json()) as ChatResponse;
}

export async function checkHealth(): Promise<{ ok: boolean; service: string; skills: number }> {
  const response = await fetch(`${getApiBase()}/health`);
  if (!response.ok) {
    await handleError(response);
  }
  return await response.json();
}

export async function getApiHealth(): Promise<ApiHealthResponse> {
  const response = await fetch(`${getApiBase()}/api/health`);
  if (!response.ok) {
    await handleError(response);
  }
  return await response.json();
}

export async function getAgentStatus(): Promise<AgentStatusResponse> {
  const response = await fetch(`${getApiBase()}/api/status`);
  if (!response.ok) {
    await handleError(response);
  }
  return await response.json();
}

export async function listSkills(): Promise<SkillManifest[]> {
  const response = await fetch(`${getApiBase()}/skills`);
  if (!response.ok) {
    await handleError(response);
  }
  const data = await response.json();
  return data.skills ?? [];
}

export async function submitWorkflow(request: string): Promise<{ ok: boolean; task_id: string }> {
  const response = await fetch(`${getApiBase()}/workflow/submit`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ request }),
  });
  if (!response.ok) {
    await handleError(response);
  }
  return await response.json();
}

export async function getWorkflowStatus(taskId: string): Promise<{ task: WorkflowTask; traces: TraceRecord[] }> {
  const response = await fetch(`${getApiBase()}/workflow/${taskId}/status`);
  if (!response.ok) {
    await handleError(response);
  }
  return await response.json();
}

export async function getWorkflowResult(taskId: string): Promise<{ ok: boolean; task: WorkflowTask; traces: TraceRecord[] }> {
  const response = await fetch(`${getApiBase()}/workflow/${taskId}/result`);
  if (!response.ok) {
    await handleError(response);
  }
  return await response.json();
}
