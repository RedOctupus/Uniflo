import { afterEach, describe, expect, it, vi } from "vitest";

import {
  chatCompletionNonStream,
  chatCompletionStream,
  chatMultipart,
  fetchChatSession,
} from "@/lib/api";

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

describe("chat workspace folder scope payloads", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it("adds root and subpath to non-stream chat only when folder search is enabled", async () => {
    const fetchMock = vi.fn(async (_input: RequestInfo | URL, _init?: RequestInit) =>
      new Response(JSON.stringify({ choices: [{ message: { content: "ok" } }] }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await chatCompletionNonStream("uniflo", "hello", "s1", {
      timeoutMs: 0,
      enableWorkspaceSearch: true,
      workspaceRootId: "home",
      workspaceSubpath: "Documents/ProjectA",
    });

    let body = JSON.parse(fetchMock.mock.calls[0][1]?.body as string) as Record<string, unknown>;
    expect(body.workspace_root_id).toBe("home");
    expect(body.workspace_subpath).toBe("Documents/ProjectA");

    await chatCompletionNonStream("uniflo", "hello", "s1", {
      timeoutMs: 0,
      enableWorkspaceSearch: false,
      workspaceRootId: "home",
      workspaceSubpath: "Documents/ProjectA",
    });

    body = JSON.parse(fetchMock.mock.calls[1][1]?.body as string) as Record<string, unknown>;
    expect(body.enable_workspace_search).toBe(false);
    expect(body.workspace_root_id).toBeUndefined();
    expect(body.workspace_subpath).toBeUndefined();
  });

  it("adds root and subpath to stream chat", async () => {
    const fetchMock = vi.fn(async (_input: RequestInfo | URL, _init?: RequestInit) =>
      new Response('data: {"choices":[{"delta":{"content":"ok"}}]}\n\ndata: [DONE]\n\n', {
        status: 200,
        headers: { "Content-Type": "text/event-stream" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const chunks = [];
    for await (const chunk of chatCompletionStream("uniflo", "hello", "s1", {
      includeRawPayload: false,
      enableWorkspaceSearch: true,
      workspaceRootId: "workspace",
      workspaceSubpath: "notes",
    })) {
      chunks.push(chunk);
    }

    const body = JSON.parse(fetchMock.mock.calls[0][1]?.body as string) as Record<string, unknown>;
    expect(body.workspace_root_id).toBe("workspace");
    expect(body.workspace_subpath).toBe("notes");
    expect(chunks.length).toBeGreaterThan(0);
  });

  it("parses file blocked stream events", async () => {
    const payload = {
      choices: [
        {
          delta: {
            uniflo_file_blocked: {
              event_id: "file_blocked_1",
              tool_name: "exec",
              operation: "exec",
              path: "C:\\Users\\me\\Downloads\\a.docx",
              reason: "file_locked",
              message: "文件正在被其他程序占用",
              retryable: true,
            },
          },
        },
      ],
    };
    const fetchMock = vi.fn(async (_input: RequestInfo | URL, _init?: RequestInit) =>
      new Response(`data: ${JSON.stringify(payload)}\n\ndata: [DONE]\n\n`, {
        status: 200,
        headers: { "Content-Type": "text/event-stream" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const chunks = [];
    for await (const chunk of chatCompletionStream("uniflo", "hello", "s1", {
      includeRawPayload: false,
    })) {
      chunks.push(chunk);
    }

    expect(chunks[0].fileBlocked?.event_id).toBe("file_blocked_1");
    expect(chunks[0].fileBlocked?.reason).toBe("file_locked");
  });

  it("adds root and subpath to multipart chat", async () => {
    const fetchMock = vi.fn(async (_input: RequestInfo | URL, _init?: RequestInit) =>
      new Response(JSON.stringify({ choices: [{ message: { content: "ok" } }] }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await chatMultipart(
      "hello",
      [new File(["hello"], "hello.txt", { type: "text/plain" })],
      "s1",
      {
        enableWorkspaceSearch: true,
        workspaceRootId: "home",
        workspaceSubpath: "Desktop",
        skipClientMarkdownRender: true,
      },
    );

    const body = fetchMock.mock.calls[0][1]?.body as FormData;
    expect(body.get("workspace_root_id")).toBe("home");
    expect(body.get("workspace_subpath")).toBe("Desktop");
  });
});
