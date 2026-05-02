import { useCallback, useEffect, useState } from "react";
import { fetchWorkspaceRoots, type WorkspaceRootInfo } from "@/lib/api";

export type RootsLoadState = "pending" | "ok" | "err";

/** 拉取 GET /api/workspace/roots；失败时可 refetchRoots 重试 */
export function useWorkspaceRoots() {
  const [roots, setRoots] = useState<WorkspaceRootInfo[]>([]);
  const [rootsLoad, setRootsLoad] = useState<RootsLoadState>("pending");
  const [attempt, setAttempt] = useState(0);

  const refetchRoots = useCallback(() => {
    setRootsLoad("pending");
    setAttempt((a) => a + 1);
  }, []);

  useEffect(() => {
    let alive = true;
    fetchWorkspaceRoots()
      .then((r) => {
        if (!alive) return;
        setRoots(r);
        setRootsLoad("ok");
      })
      .catch(() => {
        if (!alive) return;
        setRoots([]);
        setRootsLoad("err");
      });
    return () => {
      alive = false;
    };
  }, [attempt]);

  return { roots, rootsLoad, refetchRoots };
}
