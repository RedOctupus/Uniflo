import { useEffect, useState } from "react";
import { fetchHealth, type HealthInfo } from "@/lib/api";

export function SafeEdit() {
  const [health, setHealth] = useState<HealthInfo | null>(null);

  useEffect(() => {
    let alive = true;
    (async () => {
      const h = await fetchHealth();
      if (alive) setHealth(h);
    })();
    return () => {
      alive = false;
    };
  }, []);

  return (
    <div className="mx-auto max-w-2xl space-y-8">
      <h1 className="text-2xl font-bold text-ink dark:text-white">UniFlo Safe Edit</h1>
      <p className="rounded-xl border border-surface-border bg-surface-card/80 px-4 py-3 text-sm text-ink-muted">
        当前后端工作区：
        {health?.workspace ? (
          <code className="ml-1 break-all text-ink">{health.workspace}</code>
        ) : (
          <span className="text-warn"> 未连接（请运行 uniflo serve）</span>
        )}
      </p>
      <div className="rounded-2xl border border-dashed border-surface-border bg-white px-6 py-12 text-center text-sm text-ink-muted dark:bg-ink">
        无独立「安全编辑」API。请在 <strong className="text-ink dark:text-white">对话</strong>{" "}
        用自然语言描述修改需求。
      </div>
    </div>
  );
}
