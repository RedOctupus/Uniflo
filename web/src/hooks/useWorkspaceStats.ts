import { useEffect, useState } from "react";
import { fetchWorkspaceStats } from "@/lib/api";

/** 侧栏等：拉取工作区所在卷的磁盘占用百分比（需 uniflo serve） */
export function useWorkspaceDiskPercent(): number | null {
  const [pct, setPct] = useState<number | null>(null);

  useEffect(() => {
    let alive = true;
    const load = async () => {
      const s = await fetchWorkspaceStats();
      if (!alive || !s) return;
      if (s.disk_used_percent != null) setPct(s.disk_used_percent);
    };
    void load();
    const id = window.setInterval(() => void load(), 60_000);
    return () => {
      alive = false;
      window.clearInterval(id);
    };
  }, []);

  return pct;
}
