import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";

import { AppStateProvider } from "@/context/AppState";
import { ChatSessionProvider } from "@/context/ChatSessionContext";
import { ChatStreamProvider } from "@/context/ChatStreamContext";
import { RightSidebar } from "@/components/RightSidebar";
import { AIHome } from "@/pages/AIHome";
import { fetchChatSession } from "@/lib/api";

type Snapshot = Awaited<ReturnType<typeof fetchChatSession>>;

const snapshots: Record<string, Snapshot> = {};

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return {
    ...actual,
    fetchModelId: vi.fn(async () => "uniflo"),
    fetchChatSession: vi.fn(async (sessionId: string) => {
      return (
        snapshots[sessionId] || {
          session_id: sessionId,
          session_key: `api:${sessionId}`,
          status: "idle",
          messages: [],
          metadata: {},
        }
      );
    }),
    generateSessionTitle: vi.fn(async () => "长请求"),
    fetchRuntimeStatus: vi.fn(async () => null),
  };
});

function setSnapshot(sessionId: string, snapshot: Partial<Snapshot>) {
  snapshots[sessionId] = {
    session_id: sessionId,
    session_key: `api:${sessionId}`,
    status: "idle",
    messages: [],
    metadata: {},
    ...snapshot,
  };
}

function renderHome() {
  return render(
    <AppStateProvider>
      <ChatSessionProvider>
        <ChatStreamProvider>
          <AIHome toast={vi.fn()} />
        </ChatStreamProvider>
      </ChatSessionProvider>
    </AppStateProvider>,
  );
}

function renderSidebarAndHome(initialPath = "/storage") {
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <AppStateProvider>
        <ChatSessionProvider>
          <ChatStreamProvider>
            <Routes>
              <Route
                path="/storage"
                element={
                  <>
                    <div>Storage page</div>
                    <RightSidebar />
                  </>
                }
              />
              <Route path="/" element={<AIHome toast={vi.fn()} />} />
            </Routes>
          </ChatStreamProvider>
        </ChatSessionProvider>
      </AppStateProvider>
    </MemoryRouter>,
  );
}

describe("AIHome resume", () => {
  beforeEach(() => {
    for (const key of Object.keys(snapshots)) delete snapshots[key];
    vi.clearAllMocks();
    const store: Record<string, string> = {};
    const storage = {
      getItem: vi.fn((key: string) => store[key] ?? null),
      setItem: vi.fn((key: string, value: string) => {
        store[key] = value;
      }),
      removeItem: vi.fn((key: string) => {
        delete store[key];
      }),
      clear: vi.fn(() => {
        for (const key of Object.keys(store)) delete store[key];
      }),
    };
    Object.defineProperty(window, "localStorage", { value: storage, configurable: true });
    Object.defineProperty(window, "sessionStorage", { value: storage, configurable: true });
    Object.defineProperty(window, "matchMedia", {
      value: vi.fn(() => ({
        matches: false,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      })),
      configurable: true,
    });
    Element.prototype.scrollIntoView = vi.fn();
  });

  it("restores assistant draft as streaming content", async () => {
    localStorage.setItem("uniflo.chatSessionId", "session");
    setSnapshot("session", {
      status: "streaming",
      messages: [{ role: "user", content: "long request" }],
      metadata: {
        pending_user_turn: true,
        runtime_checkpoint: {
          phase: "streaming",
          assistant_message: { role: "assistant", content: "partial draft" },
        },
      },
    });

    renderHome();

    await waitFor(() => expect(screen.getByText("long request")).toBeTruthy());
    expect(screen.getByText("partial draft")).toBeTruthy();
    expect(screen.queryByText("请求失败")).toBeNull();
  });

  it("uses persisted active session id when loading backend snapshot", async () => {
    localStorage.setItem("uniflo.chatSessionId", "persisted-session");
    setSnapshot("persisted-session", {
      messages: [{ role: "user", content: "persisted request" }],
    });

    renderHome();

    await waitFor(() => expect(fetchChatSession).toHaveBeenCalledWith("persisted-session"));
    expect(screen.getByText("persisted request")).toBeTruthy();
  });

  it("does not render empty assistant messages from server history", async () => {
    localStorage.setItem("uniflo.chatSessionId", "empty-assistant");
    setSnapshot("empty-assistant", {
      messages: [
        { role: "user", content: "visible user" },
        { role: "assistant", content: "   " },
      ],
    });

    renderHome();

    await waitFor(() => expect(screen.getByText("visible user")).toBeTruthy());
    expect(screen.queryByText("◆ Uniflo")).toBeNull();
  });

  it("does not create a placeholder conversation before real chat content exists", async () => {
    localStorage.setItem("uniflo.chatSessionId", "blank-session");

    renderHome();

    await waitFor(() => expect(fetchChatSession).toHaveBeenCalledWith("blank-session"));
    expect(localStorage.getItem("uniflo.chatSessionsIndex")).toBeNull();
  });

  it("opens the selected history item and loads its backend snapshot", async () => {
    localStorage.setItem("uniflo.chatSessionId", "current-session");
    localStorage.setItem(
      "uniflo.chatSessionsIndex",
      JSON.stringify([
        { id: "target-session", title: "Target chat", updatedAt: 2 },
        { id: "current-session", title: "Current chat", updatedAt: 1 },
      ]),
    );
    setSnapshot("target-session", {
      messages: [{ role: "user", content: "target request" }],
    });

    renderSidebarAndHome();
    fireEvent.click(screen.getByTitle("Target chat"));

    await waitFor(() => expect(fetchChatSession).toHaveBeenCalledWith("target-session"));
    expect(screen.getByText("target request")).toBeTruthy();
  });
});
