import { act, renderHook } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";

import { useChatHistory } from "@/hooks/useChatHistory";

describe("useChatHistory", () => {
  beforeEach(() => {
    try {
      localStorage.removeItem("uniflo.chatHistory.history-1");
    } catch {
      /* ignore */
    }
    sessionStorage.removeItem("uniflo.chatHistory.history-1");
  });

  it("persists status, source, and stream audit fields", () => {
    const { result } = renderHook(() => useChatHistory("history-1", []));

    act(() => {
      result.current.setMessages([
        {
          role: "assistant",
          content: "partial",
          status: "streaming",
          source: "server",
          progressText: "tool",
          executionPlanText: "ls .",
          thinkingText: "think",
          streamRawText: "raw",
        },
      ]);
    });

    const raw =
      (() => {
        try {
          return localStorage.getItem("uniflo.chatHistory.history-1");
        } catch {
          return null;
        }
      })() ?? sessionStorage.getItem("uniflo.chatHistory.history-1");
    expect(raw).toBeTruthy();
    const saved = JSON.parse(raw || "[]");
    expect(saved[0]).toMatchObject({
      role: "assistant",
      content: "partial",
      status: "streaming",
      source: "server",
      progressText: "tool",
      executionPlanText: "ls .",
      thinkingText: "think",
      streamRawText: "raw",
    });
  });
});
