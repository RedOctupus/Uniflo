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

/** 升级：若尚无按会话映射，则把历史「全局指针」复制到当前索引中的全部会话（一次）。 */
export function migrateLegacyGlobalToSessions(sessionIds: string[]) {
  if (sessionIds.length === 0) return;
  const m = loadMapRaw();
  if (Object.keys(m).length > 0) return;
  const g = readGlobalPointer();
  if (!g) return;
  const next: Record<string, string> = { ...m };
  for (const id of sessionIds) {
    if (id) next[id] = g;
  }
  saveMap(next);
}

export function getTaskWorkspaceBinding(sessionId: string): string {
  if (!sessionId) return "";
  const m = loadMapRaw();
  return (m[sessionId] ?? "").trim();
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
