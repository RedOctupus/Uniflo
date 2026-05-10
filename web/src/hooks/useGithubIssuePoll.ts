import { useEffect, useRef } from "react";
import { createWorkspaceTodo, fetchGithubIssueWatchPoll, type GithubIssueWatchEvent } from "@/lib/api";
import {
  emitGithubIssueWatchEvents,
  githubIssueTodoTitle,
} from "@/lib/githubIssueAlerts";
import { getTaskWorkspaceBinding } from "@/lib/sessionTaskWorkspace";

const POLL_MS = 10_000;

/**
 * 轮询服务端 GitHub Issues  watcher：弹 Toast、写入会话/工作区侧聊天上下文、在给定会话绑定的任务工作区里记一条待办。
 */
export function useGithubIssuePoll(options: {
  sessionId: string;
  toast: (m: string, t?: "ok" | "err" | "info") => void;
  /** 与桌面/「通知类」toast 对齐；关掉时仍可写入对话与工作区台账 */
  desktopAlertsEnabled: boolean;
}): void {
  const { sessionId, toast, desktopAlertsEnabled } = options;
  const sessionRef = useRef(sessionId);

  sessionRef.current = sessionId;

  useEffect(() => {
    let cancelled = false;

    async function burstTodo(ev: GithubIssueWatchEvent) {
      const wid = getTaskWorkspaceBinding(sessionRef.current);
      if (!wid) return;
      try {
        await createWorkspaceTodo(wid, {
          title: githubIssueTodoTitle(ev),
          status: "pending",
          source: "github_issue_watch",
          metadata: {
            html_url: ev.html_url,
            repo: ev.repo,
            number: ev.number,
          },
        });
      } catch {
        /* 工作台可能离线或 id 失效；静默 */
      }
    }

    async function tick() {
      if (cancelled) return;
      try {
        const { enabled, events } = await fetchGithubIssueWatchPoll();
        if (cancelled || !enabled || !events.length) return;

        emitGithubIssueWatchEvents(events);

        if (desktopAlertsEnabled) {
          for (const ev of events) {
            const hint = `${ev.repo} · 新 Issue #${ev.number}：${ev.title}`.slice(0, 240);
            toast(hint, "info");
          }
        }

        for (const ev of events) await burstTodo(ev);

        try {
          window.dispatchEvent(new Event("uniflo-task-workspace-mutated"));
        } catch {
          /* noop */
        }
      } catch {
        /* offline */
      }
    }

    void tick();
    const id = window.setInterval(() => void tick(), POLL_MS);
    return () => {
      cancelled = true;
      window.clearInterval(id);
    };
  }, [toast, desktopAlertsEnabled]);
}
