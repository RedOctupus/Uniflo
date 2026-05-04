import React, { createContext, useCallback, useContext, useMemo, useRef, useState } from "react";

import {
  cancelChatSession,
  chatCompletionStream,
  renderMarkdownToHtml,
  type ChatSearchOptions,
} from "@/lib/api";

export type ChatStreamStatus = "streaming" | "completed" | "failed" | "cancelled";

export type ChatStreamState = {
  sessionId: string;
  content: string;
  html?: string;
  progressText: string;
  thinkingText: string;
  streamRawText: string;
  streamPulse: number;
  status: ChatStreamStatus;
  error?: string;
};

type StartStreamArgs = {
  model: string;
  userText: string;
  sessionId: string;
  search: ChatSearchOptions;
};

type ChatStreamCtx = {
  getStream: (sessionId: string) => ChatStreamState | undefined;
  startStream: (args: StartStreamArgs) => void;
  cancelStream: (sessionId: string) => Promise<void>;
};

const Ctx = createContext<ChatStreamCtx | null>(null);
const RAW_CAP = 200_000;

function formatStreamError(e: unknown): string {
  if (typeof DOMException !== "undefined" && e instanceof DOMException && e.name === "AbortError") {
    return "请求已取消";
  }
  return e instanceof Error ? e.message : String(e);
}

export function ChatStreamProvider({ children }: { children: React.ReactNode }) {
  const [streams, setStreams] = useState<Record<string, ChatStreamState>>({});
  const controllersRef = useRef<Record<string, AbortController>>({});

  const startStream = useCallback((args: StartStreamArgs) => {
    const controller = new AbortController();
    controllersRef.current[args.sessionId] = controller;
    setStreams((prev) => ({
      ...prev,
      [args.sessionId]: {
        sessionId: args.sessionId,
        content: "",
        progressText: "正在连接服务器…",
        thinkingText: "",
        streamRawText: "",
        streamPulse: 0,
        status: "streaming",
      },
    }));

    void (async () => {
      let acc = "";
      let accProgress = "";
      let accThinking = "";
      let accRaw = "";
      let streamPulse = 0;
      try {
        for await (const piece of chatCompletionStream(args.model, args.userText, args.sessionId, {
          ...args.search,
          signal: controller.signal,
        })) {
          if (piece.content) acc += piece.content;
          if (piece.progress) {
            accProgress =
              !accProgress || accProgress === "正在连接服务器…"
                ? piece.progress
                : `${accProgress}\n${piece.progress}`;
          }
          if (piece.thinking) accThinking += piece.thinking;
          if (piece.rawPayload) {
            accRaw = accRaw ? `${accRaw}\n\n----\n\n${piece.rawPayload}` : piece.rawPayload;
            if (accRaw.length > RAW_CAP) accRaw = accRaw.slice(-RAW_CAP);
          }
          if (piece.finishReason != null && piece.finishReason !== "") {
            const fr = `\n[finish_reason: ${piece.finishReason}]`;
            accRaw = accRaw ? accRaw + fr : fr.trim();
            if (accRaw.length > RAW_CAP) accRaw = accRaw.slice(-RAW_CAP);
          }
          if (piece.heartbeat !== undefined) streamPulse += 1;
          setStreams((prev) => ({
            ...prev,
            [args.sessionId]: {
              sessionId: args.sessionId,
              content: acc,
              progressText: accProgress,
              thinkingText: accThinking,
              streamRawText: accRaw,
              streamPulse,
              status: "streaming",
            },
          }));
        }
        const html = acc.trim() ? await renderMarkdownToHtml(acc) : undefined;
        setStreams((prev) => ({
          ...prev,
          [args.sessionId]: {
            sessionId: args.sessionId,
            content: acc,
            ...(html ? { html } : {}),
            progressText: accProgress,
            thinkingText: accThinking,
            streamRawText: accRaw,
            streamPulse,
            status: "completed",
          },
        }));
      } catch (e) {
        const message = formatStreamError(e);
        const wasAbort =
          typeof DOMException !== "undefined" && e instanceof DOMException && e.name === "AbortError";
        setStreams((prev) => ({
          ...prev,
          [args.sessionId]: {
            sessionId: args.sessionId,
            content: acc,
            progressText: accProgress,
            thinkingText: accThinking,
            streamRawText: accRaw,
            streamPulse,
            status: wasAbort ? "cancelled" : "failed",
            error: message,
          },
        }));
      } finally {
        delete controllersRef.current[args.sessionId];
      }
    })();
  }, []);

  const cancelStream = useCallback(async (sessionId: string) => {
    await cancelChatSession(sessionId);
    controllersRef.current[sessionId]?.abort();
    setStreams((prev) => {
      const cur = prev[sessionId];
      if (!cur) return prev;
      return { ...prev, [sessionId]: { ...cur, status: "cancelled" } };
    });
  }, []);

  const getStream = useCallback((sessionId: string) => streams[sessionId], [streams]);

  const value = useMemo(() => ({ getStream, startStream, cancelStream }), [getStream, startStream, cancelStream]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useChatStream() {
  const v = useContext(Ctx);
  if (!v) throw new Error("useChatStream outside ChatStreamProvider");
  return v;
}
