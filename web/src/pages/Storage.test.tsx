import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AppStateProvider } from "@/context/AppState";
import { ChatSessionProvider } from "@/context/ChatSessionContext";
import { Storage } from "@/pages/Storage";

vi.mock("@/pages/Library", () => ({
  Library: ({ basePath, embedded }: { basePath?: string; embedded?: boolean }) => (
    <div>
      Library mounted {basePath} {embedded ? "embedded" : "standalone"}
    </div>
  ),
}));

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return {
    ...actual,
    fetchModelId: vi.fn(async () => "uniflo"),
    fetchWorkspaceList: vi.fn(async () => ({
      root: "workspace",
      path: "",
      root_abs: "/tmp/workspace",
      truncated: false,
      entries: [],
    })),
    fetchWorkspaceRoots: vi.fn(async () => [
      {
        id: "workspace",
        source: "builtin",
        label: "AI 默认工作区",
        description: "Workspace",
        path: "/tmp/workspace",
      },
    ]),
  };
});

function renderStorage(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AppStateProvider>
        <ChatSessionProvider>
          <Routes>
            <Route path="/storage/*" element={<Storage toast={vi.fn()} />} />
          </Routes>
        </ChatSessionProvider>
      </AppStateProvider>
    </MemoryRouter>,
  );
}

describe("Storage routes", () => {
  beforeEach(() => {
    Object.defineProperty(window, "matchMedia", {
      value: vi.fn(() => ({
        matches: false,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      })),
      configurable: true,
    });
  });

  it("mounts library views inside storage", async () => {
    renderStorage("/storage/library/sources");

    expect(await screen.findByText(/Library mounted/)).toBeTruthy();
    expect(screen.getByText(/\/storage\/library/)).toBeTruthy();
    expect(screen.getByText(/embedded/)).toBeTruthy();
  });
});
