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
  return (import.meta.env.VITE_API_URL as string | undefined) ?? "http://127.0.0.1:8000";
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
            if (eventData.type === "status") streamHandler?.onStatus?.(eventData);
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

export async function getChatHistory(sessionId: string): Promise<any[]> {
  const response = await fetch(`${getApiBase()}/api/chat/${sessionId}/history`);
  if (!response.ok) {
    await handleError(response);
  }
  const data = await response.json();
  return data.messages || [];
}

export interface ChatSession {
  session_id: string;
  status: string;
  updated_at: string;
  last_message_summary?: string;
  last_message_role?: string;
}

export async function listChatSessions(limit = 50): Promise<ChatSession[]> {
  const response = await fetch(`${getApiBase()}/api/chat/sessions?limit=${limit}`);
  if (!response.ok) {
    await handleError(response);
  }
  const data = await response.json();
  return data.sessions || [];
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

export async function submitWorkflow(request: string): Promise<{ ok: boolean; task_id: string; run_id: string }> {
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

export interface UserSkillAsset {
  asset_id: string;
  skill_id: string;
  user_id: string;
  display_name: string;
  installed_from_market_id?: string;
  created_at: string;
}

export async function listUserSkillAssets(): Promise<UserSkillAsset[]> {
  const response = await fetch(`${getApiBase()}/assets/skill`);
  if (!response.ok) {
    await handleError(response);
  }
  const data = await response.json();
  return data.items || [];
}

export async function deleteUserSkillAsset(assetId: string): Promise<{ ok: boolean }> {
  const response = await fetch(`${getApiBase()}/assets/skill/${assetId}`, {
    method: "DELETE",
  });
  if (!response.ok) {
    await handleError(response);
  }
  return await response.json();
}
export interface MarketItem {
  market_id: string;
  item_type: string;
  source_second_level_skill_id?: string;
  source_skill_id?: string;
  name: string;
  description: string;
  category: string;
  tags: string[];
  publisher: string;
  published_at: string;
  status: string;
  installed?: boolean;
}

export async function publishMarketItem(assetId: string, itemType: string, name: string, description: string): Promise<{ status: string; asset_id: string }> {
  const response = await fetch(`${getApiBase()}/market/publish`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ asset_id: assetId, item_type: itemType, name, description, category: "default", tags: [] }),
  });
  if (!response.ok) {
    await handleError(response);
  }
  return await response.json();
}

export async function listMarketItems(): Promise<MarketItem[]> {
  const response = await fetch(`${getApiBase()}/market/items`);
  if (!response.ok) {
    await handleError(response);
  }
  const data = await response.json();
  return data.items || [];
}

export async function installMarketItem(marketId: string): Promise<{ status: string; asset_id: string }> {
  const response = await fetch(`${getApiBase()}/market/install`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ market_id: marketId }),
  });
  if (!response.ok) {
    await handleError(response);
  }
  return await response.json();
}

export interface SecondLevelSkillAsset {
  asset_id: string;
  second_level_skill_id: string;
  user_id: string;
  display_name: string;
  status: string;
  installed_from_market_id?: string;
  asset_created_at: string;

  name: string;
  description: string;
  category: string;
  tags: string[];
  source_run_id?: string;
  input_contract_summary: Record<string, unknown>;
  output_contract_summary: Record<string, unknown>;
  dependency_summary: Record<string, unknown>;
  definition_summary: Record<string, unknown>;
  template_created_at: string;
}

export async function saveSecondLevelSkill(runId: string, name: string, description: string): Promise<{ status: string; asset_id: string; second_level_skill_id: string }> {
  const response = await fetch(`${getApiBase()}/assets/second_level_skill`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ run_id: runId, name, description, category: "default", tags: [] }),
  });
  if (!response.ok) {
    await handleError(response);
  }
  return await response.json();
}

export async function listSecondLevelSkills(): Promise<SecondLevelSkillAsset[]> {
  const response = await fetch(`${getApiBase()}/assets/second_level_skill`);
  if (!response.ok) {
    await handleError(response);
  }
  const data = await response.json();
  return data.items || [];
}

export async function updateSecondLevelSkillAsset(assetId: string, displayName: string): Promise<{ ok: boolean }> {
  const response = await fetch(`${getApiBase()}/assets/second_level_skill/${assetId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ display_name: displayName }),
  });
  if (!response.ok) {
    await handleError(response);
  }
  return await response.json();
}

export async function deleteSecondLevelSkill(assetId: string): Promise<{ ok: boolean }> {
  const response = await fetch(`${getApiBase()}/assets/second_level_skill/${assetId}`, {
    method: "DELETE",
  });
  if (!response.ok) {
    await handleError(response);
  }
  return await response.json();
}

// --- Phase 6 Run-centric APIs ---

export async function getRuns(limit = 50, offset = 0): Promise<any[]> {
  const response = await fetch(`${getApiBase()}/runs?limit=${limit}&offset=${offset}`);
  if (!response.ok) {
    await handleError(response);
  }
  const data = await response.json();
  return data.runs || [];
}

export async function getRunDetail(runId: string): Promise<any> {
  const response = await fetch(`${getApiBase()}/runs/${runId}/detail`);
  if (!response.ok) {
    await handleError(response);
  }
  return await response.json();
}

// --- Background Jobs APIs ---

export async function getBackgroundJobs(): Promise<any[]> {
  const response = await fetch(`${getApiBase()}/jobs`);
  if (!response.ok) {
    await handleError(response);
  }
  const data = await response.json();
  return data.items || [];
}

export async function createBackgroundJob(templateId: string, name: string, scheduleType: string = "one_off", scheduleConfigJson: any = {}): Promise<any> {
  const response = await fetch(`${getApiBase()}/jobs`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ template_id: templateId, name, schedule_type: scheduleType, schedule_config_json: scheduleConfigJson }),
  });
  if (!response.ok) {
    await handleError(response);
  }
  return await response.json();
}

export async function getBackgroundJobDetail(jobId: string): Promise<any> {
  const response = await fetch(`${getApiBase()}/jobs/${jobId}/detail`);
  if (!response.ok) {
    await handleError(response);
  }
  return await response.json();
}

export async function controlBackgroundJob(jobId: string, action: 'pause' | 'resume' | 'terminate'): Promise<any> {
  const response = await fetch(`${getApiBase()}/jobs/${jobId}/${action}`, {
    method: "POST"
  });
  if (!response.ok) {
    await handleError(response);
  }
  return await response.json();
}

// --- Settings & Governance APIs ---

export async function getDatasources(): Promise<any> {
  const response = await fetch(`${getApiBase()}/settings/datasources`);
  if (!response.ok) {
    await handleError(response);
  }
  return await response.json();
}

export async function getSystemParams(): Promise<any> {
  const response = await fetch(`${getApiBase()}/settings/system_params`);
  if (!response.ok) {
    await handleError(response);
  }
  return await response.json();
}

export async function triggerCleanup(daysToKeep: number = 30): Promise<any> {
  const response = await fetch(`${getApiBase()}/settings/cleanup?days_to_keep=${daysToKeep}`, {
    method: "POST"
  });
  if (!response.ok) {
    await handleError(response);
  }
  return await response.json();
}

export async function exportSettingsData(entity: string = "runs"): Promise<any> {
  const response = await fetch(`${getApiBase()}/settings/export?entity=${entity}`);
  if (!response.ok) {
    await handleError(response);
  }
  return await response.json();
}
