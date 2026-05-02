import { useChatSession } from "@/context/ChatSessionContext";

/** 当前对话会话 id（与右侧边栏「新建 / 历史」联动；亦用于摘要、整理等请求的会话关联） */
export function useSessionId(): string {
  return useChatSession().sessionId;
}
