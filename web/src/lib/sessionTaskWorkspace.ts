/**
 * 会话策略 B：每个聊天会话单独绑定任务工作区 id（可多会话指向同一 workspace）。
 * 运行时真相仍在后端 TaskWorkspace；此处仅保存「本对话引用哪个 id」。
 */

export const CURRENT_TASK_WORKSPACE_KEY = "uniflo.currentTaskWorkspaceId";

const SESSION_MAP_KEY = "uniflo.chatSessionTaskWorkspace";

function readGlobalPointer(): string {
  try {
    return localStorage.getItem(CURRENT_TASK_WORKSPACE_KEY)?.trim() ?? "";
  } catch {
    return "";
  }
}

function loadMapRaw(): Record<string, string> {
  try {
    const raw = localStorage.getItem(SESSION_MAP_KEY);
    if (!raw) return {};
    const j = JSON.parse(raw) as unknown;
    if (!j || typeof j !== "object") return {};
    const out: Record<string, string> = {};
    for (const [k, v] of Object.entries(j as Record<string, unknown>)) {
      if (typeof k !== "string" || typeof v !== "string") continue;
      const t = v.trim();
      if (t) out[k] = t;
    }
    return out;
  } catch {
    return {};
  }
}

function saveMap(m: Record<string, string>) {
  try {
    localStorage.setItem(SESSION_MAP_KEY, JSON.stringify(m));
  } catch {
    /* ignore */
  }
}

/**
 * 升级：若尚无按会话映射，则把历史「全局指针」仅绑定到当前活跃会话（一次）。
 * 以前错误地把同一工作区写入索引里的全部会话，导致侧栏每条历史都读到同一条 `ws-chat:` transcript（串台）。
 *
 * 约束：禁止改为「对会话列表循环写入映射」；新增迁移逻辑须有代码评审。
 */
export function migrateLegacyGlobalToSessions(currentSessionId: string) {
  const sid = currentSessionId.trim();
  if (!sid) return;
  const m = loadMapRaw();
  if (Object.keys(m).length > 0) return;
  const g = readGlobalPointer();
  if (!g) return;
  saveMap({ ...m, [sid]: g });
}

/** 返回绑定到该任务工作区的聊天会话 id 列表（仅本地会话→工作区映射，不含顺序保证）。 */
export function listSessionIdsBoundToWorkspace(workspaceId: string): string[] {
  const wid = workspaceId.trim();
  if (!wid) return [];
  const m = loadMapRaw();
  const out: string[] = [];
  for (const [sid, w] of Object.entries(m)) {
    if (w === wid && sid) out.push(sid);
  }
  return out;
}

export function getTaskWorkspaceBinding(sessionId: string): string {
  if (!sessionId) return "";
  const m = loadMapRaw();
  return (m[sessionId] ?? "").trim();
}

/**
 * Chat 持久化用的 scope：`sessionId` 或 `ws-chat:<workspaceId>`。
 * 必须用当前 `sessionId` 同步读绑定（配合 React 里对绑定缓存 state 的依赖），勿仅用异步刷新的 state 拼 `ws-chat:`，
 * 否则切换侧栏历史时会先渲染上一会话的工作区 transcript（串台）。
 */
export function resolveChatHistoryScopeForSession(sessionId: string): string {
  const sid = sessionId.trim();
  if (!sid) return sid;
  const wid = getTaskWorkspaceBinding(sid).trim();
  return wid ? `ws-chat:${wid}` : sid;
}

/** 绑定本对话与任务工作区；并更新全局指针（工作台跳转 / 轮询回退用）。 */
export function setTaskWorkspaceBinding(sessionId: string, workspaceId: string) {
  const sid = sessionId.trim();
  const wid = workspaceId.trim();
  if (!sid || !wid) return;
  const m = loadMapRaw();
  m[sid] = wid;
  saveMap(m);
  try {
    localStorage.setItem(CURRENT_TASK_WORKSPACE_KEY, wid);
  } catch {
    /* ignore */
  }
}

export function clearTaskWorkspaceBinding(sessionId: string) {
  const sid = sessionId.trim();
  if (!sid) return;
  const m = loadMapRaw();
  if (!(sid in m)) return;
  const removed = m[sid];
  delete m[sid];
  saveMap(m);
  try {
    const g = readGlobalPointer();
    if (g && g === removed) {
      const stillUsed = Object.values(m).some((x) => x === g);
      if (!stillUsed) localStorage.removeItem(CURRENT_TASK_WORKSPACE_KEY);
    }
  } catch {
    /* ignore */
  }
}

/** 侧边栏等：是否已有任务工作区绑定（同 id 可被多会话引用）。 */
export function sessionHasTaskWorkspaceBinding(sessionId: string): boolean {
  return getTaskWorkspaceBinding(sessionId).length > 0;
}
