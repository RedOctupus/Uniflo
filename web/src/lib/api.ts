/** 与 `uniflo serve` 默认端口一致；开发时走 Vite proxy，无需 CORS */

const API_PREFIX = "";

export type ChatMessage = { role: "user" | "assistant"; content: string };

export async function fetchHealth(): Promise<boolean> {
  try {
    const r = await fetch(`${API_PREFIX}/health`, { method: "GET" });
    return r.ok;
  } catch {
    return false;
  }
}

export async function fetchModelId(): Promise<string> {
  const r = await fetch(`${API_PREFIX}/v1/models`);
  if (!r.ok) throw new Error(`models: ${r.status}`);
  const j = (await r.json()) as { data?: { id: string }[] };
  const id = j.data?.[0]?.id;
  if (!id) throw new Error("No model in /v1/models");
  return id;
}

export async function chatCompletionNonStream(
  model: string,
  userText: string,
  sessionId?: string,
): Promise<string> {
  const body: Record<string, unknown> = {
    model,
    stream: false,
    messages: [{ role: "user", content: userText }],
  };
  if (sessionId) body.session_id = sessionId;
  const r = await fetch(`${API_PREFIX}/v1/chat/completions`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  const j = (await r.json()) as {
    choices?: { message?: { content?: string } }[];
  };
  return j.choices?.[0]?.message?.content ?? "";
}

function* yieldSseDataLine(payload: string): Generator<string, boolean, unknown> {
  if (payload === "[DONE]") return true;
  try {
    const obj = JSON.parse(payload) as {
      choices?: { delta?: { content?: string } }[];
      error?: { message?: string };
    };
    if (obj.error?.message) {
      yield `Error: ${obj.error.message}`;
      return false;
    }
    const piece = obj.choices?.[0]?.delta?.content;
    if (piece) yield piece;
  } catch {
    /* ignore parse errors for partial chunks */
  }
  return false;
}

export async function* chatCompletionStream(
  model: string,
  userText: string,
  sessionId?: string,
): AsyncGenerator<string, void, unknown> {
  const body: Record<string, unknown> = {
    model,
    stream: true,
    messages: [{ role: "user", content: userText }],
  };
  if (sessionId) body.session_id = sessionId;
  const r = await fetch(`${API_PREFIX}/v1/chat/completions`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok || !r.body) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  const reader = r.body.getReader();
  const dec = new TextDecoder();
  let buffer = "";

  const emitBlock = function* (block: string): Generator<string, boolean, unknown> {
    for (const line of block.split("\n")) {
      const trimmed = line.trim();
      if (!trimmed.startsWith("data:")) continue;
      const payload = trimmed.slice(5).trim();
      const done = yield* yieldSseDataLine(payload);
      if (done) return true;
    }
    return false;
  };

  while (true) {
    const { done, value } = await reader.read();
    if (value) buffer += dec.decode(value, { stream: true });
    if (done) buffer += dec.decode();

    const parts = buffer.split("\n\n");
    buffer = parts.pop() ?? "";
    for (const block of parts) {
      const ended = yield* emitBlock(block);
      if (ended) return;
    }

    if (done) {
      for (const line of buffer.split("\n")) {
        const trimmed = line.trim();
        if (!trimmed.startsWith("data:")) continue;
        const payload = trimmed.slice(5).trim();
        const ended = yield* yieldSseDataLine(payload);
        if (ended) return;
      }
      break;
    }
  }
}

export type RunRecord = {
  id: string;
  status?: string;
  [k: string]: unknown;
};

export async function fetchRuns(): Promise<RunRecord[]> {
  const r = await fetch(`${API_PREFIX}/api/runs`);
  if (!r.ok) return [];
  const j = (await r.json()) as { data?: RunRecord[] };
  return j.data ?? [];
}

/** multipart：与 JSON 单条消息二选一；适合音视频/多文件（服务端当前为非流式） */
export async function chatMultipart(
  message: string,
  files: File[],
  sessionId?: string,
): Promise<string> {
  const fd = new FormData();
  fd.append("message", message);
  if (sessionId) fd.append("session_id", sessionId);
  for (const f of files) fd.append("files", f);
  const r = await fetch(`${API_PREFIX}/v1/chat/completions`, { method: "POST", body: fd });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  const j = (await r.json()) as {
    choices?: { message?: { content?: string } }[];
  };
  return j.choices?.[0]?.message?.content ?? "";
}

export async function fileToDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const fr = new FileReader();
    fr.onload = () => resolve(String(fr.result));
    fr.onerror = () => reject(fr.error);
    fr.readAsDataURL(file);
  });
}
