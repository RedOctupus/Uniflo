import type { GithubIssueWatchEvent } from "@/lib/api";

type Listener = (events: GithubIssueWatchEvent[]) => void;

const listeners = new Set<Listener>();

export function subscribeGithubIssueWatchEvents(fn: Listener): () => void {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

/** Broadcast new Issue events so AI chat / workspace side panel can persist history. */
export function emitGithubIssueWatchEvents(events: GithubIssueWatchEvent[]): void {
  if (!events.length) return;
  for (const fn of listeners) {
    try {
      fn(events);
    } catch {
      /* ignore subscriber errors */
    }
  }
}

export function githubIssueAssistantLine(ev: GithubIssueWatchEvent): string {
  const who = ev.user_login ? ` (@${ev.user_login})` : "";
  return `[GitHub · 新 Issue] ${ev.repo} #${ev.number}${who}\n标题：${ev.title}\n链接：${ev.html_url}`;
}

export function githubIssueTodoTitle(ev: GithubIssueWatchEvent): string {
  return `[GitHub] ${ev.repo} #${ev.number}: ${ev.title}`;
}
