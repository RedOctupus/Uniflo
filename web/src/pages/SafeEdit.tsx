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
      <div>
        <h1 className="text-2xl font-bold text-ink dark:text-goldNight-bright">安全编辑</h1>
        <p className="mt-1 text-sm text-ink-muted">
          本页不托管文件版本库。请通过 AI 对话让 Agent 使用 <code className="text-ink">read_file</code> /{" "}
          <code className="text-ink">edit_file</code> 等工作区工具。
        </p>
      </div>
      <p className="rounded-xl border border-surface-border bg-surface-card px-4 py-3 text-sm text-ink-muted dark:bg-night-soft">
        当前后端工作区：
        {health?.workspace ? (
          <code className="ml-1 break-all text-ink">{health.workspace}</code>
        ) : (
          <span className="text-warn"> 未连接（请运行 uniflo serve）</span>
        )}
      </p>
      <div className="rounded-2xl border border-dashed border-brand/40 bg-cream px-6 py-12 text-center text-sm text-brand/60 dark:border-goldNight-muted/50 dark:bg-night-elevated dark:text-goldNight-muted">
        无独立「安全编辑」API。请在 <strong className="text-ink dark:text-goldNight-bright">AI Home</strong>{" "}
        用自然语言描述修改需求。
      </div>
    </div>
  );
}
