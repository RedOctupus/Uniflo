import { act, renderHook } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";

import { useChatHistory } from "@/hooks/useChatHistory";

describe("useChatHistory", () => {
  beforeEach(() => {
    sessionStorage.clear();
  });

  it("persists status and source without volatile stream fields", () => {
    const { result } = renderHook(() => useChatHistory("history-1", []));

    act(() => {
      result.current.setMessages([
        {
          role: "assistant",
          content: "partial",
          status: "streaming",
          source: "server",
          progressText: "tool",
          thinkingText: "think",
          streamRawText: "raw",
        },
      ]);
    });

    const raw = sessionStorage.getItem("uniflo.chatHistory.history-1");
    expect(raw).toBeTruthy();
    const saved = JSON.parse(raw || "[]");
    expect(saved[0]).toMatchObject({
      role: "assistant",
      content: "partial",
      status: "streaming",
      source: "server",
    });
    expect(saved[0].progressText).toBeUndefined();
    expect(saved[0].thinkingText).toBeUndefined();
    expect(saved[0].streamRawText).toBeUndefined();
  });
});
