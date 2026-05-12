import { afterEach, describe, expect, it, vi } from "vitest";

import { fetchChatSession } from "@/lib/api";

describe("fetchChatSession", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("normalizes session snapshots", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({
        ok: true,
        json: async () => ({
          session_id: "s1",
          session_key: "api:s1",
          status: "streaming",
          messages: [{ role: "user", content: "hello" }],
          metadata: {
            pending_user_turn: true,
            runtime_checkpoint: {
              phase: "streaming",
              assistant_message: { role: "assistant", content: "partial" },
            },
          },
        }),
      })),
    );

    const snapshot = await fetchChatSession("s1");

    expect(snapshot.status).toBe("streaming");
    expect(snapshot.messages).toEqual([{ role: "user", content: "hello" }]);
    expect(snapshot.metadata.pending_user_turn).toBe(true);
    expect(snapshot.metadata.runtime_checkpoint?.assistant_message?.content).toBe("partial");
  });
});
