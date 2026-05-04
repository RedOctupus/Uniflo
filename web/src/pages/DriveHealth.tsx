import { useEffect, useState } from "react";
import { fetchWorkspaceStats, type WorkspaceStats } from "@/lib/api";

function formatBytes(n: number | null | undefined): string {
  if (n == null || n === undefined || Number.isNaN(n)) return "—";
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  if (n < 1024 * 1024 * 1024) return `${(n / (1024 * 1024)).toFixed(1)} MB`;
  return `${(n / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}

export function DriveHealth() {
  const [stats, setStats] = useState<WorkspaceStats | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const s = await fetchWorkspaceStats();
        if (!alive) return;
        if (!s) {
          setError("无法获取统计（请先运行 uniflo serve）");
          setStats(null);
          return;
        }
        setStats(s);
        setError(null);
      } catch (e) {
        if (alive) setError(e instanceof Error ? e.message : String(e));
      }
    })();
    return () => {
      alive = false;
    };
  }, []);

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <h1 className="text-2xl font-bold text-ink dark:text-goldNight-bright">磁盘健康</h1>
      <p className="rounded-xl border border-surface-border bg-surface-card px-4 py-3 text-sm text-ink-muted dark:bg-night-soft">
        数据来自 <code className="text-ink">GET /api/workspace/stats</code>：工作区抽样体积与所在磁盘分区用量。
      </p>

      {error && (
        <p className="rounded-xl border border-danger/30 bg-danger/5 px-4 py-3 text-sm text-danger">{error}</p>
      )}

      {stats && (
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="rounded-2xl border border-brand/40 bg-cream p-5 dark:border-goldNight-muted/50 dark:bg-night-elevated">
            <h2 className="text-sm font-semibold text-ink-muted">工作区路径</h2>
            <p className="mt-2 break-all text-sm text-ink dark:text-onDark">{stats.workspace_path}</p>
          </div>
          <div className="rounded-2xl border border-brand/40 bg-cream p-5 dark:border-goldNight-muted/50 dark:bg-night-elevated">
            <h2 className="text-sm font-semibold text-ink-muted">工作区文件（抽样）</h2>
            <p className="mt-2 text-2xl font-bold text-brand">
              {stats.file_count}
              {stats.file_count_truncated ? "+" : ""}
            </p>
            <p className="text-xs text-ink-muted">约 {formatBytes(stats.workspace_bytes)}（上限 5 万文件）</p>
          </div>
          <div className="rounded-2xl border border-brand/40 bg-cream p-5 dark:border-goldNight-muted/50 dark:bg-night-elevated">
            <h2 className="text-sm font-semibold text-ink-muted">磁盘已用</h2>
            <p className="mt-2 text-2xl font-bold text-ink dark:text-goldNight-bright">
              {stats.disk_used_percent != null ? `${stats.disk_used_percent}%` : "—"}
            </p>
            <p className="text-xs text-ink-muted">
              {formatBytes(stats.disk_used_bytes)} / {formatBytes(stats.disk_total_bytes)}
            </p>
          </div>
          <div className="rounded-2xl border border-brand/40 bg-cream p-5 dark:border-goldNight-muted/50 dark:bg-night-elevated">
            <h2 className="text-sm font-semibold text-ink-muted">可用空间</h2>
            <p className="mt-2 text-2xl font-bold text-success">{formatBytes(stats.disk_free_bytes)}</p>
          </div>
        </div>
      )}
    </div>
  );
}
