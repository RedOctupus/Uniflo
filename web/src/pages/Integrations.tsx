import { useEffect, useState } from "react";
import {
  fetchHealth,
  fetchRuns,
  fetchRuntimeStatus,
  type HealthInfo,
  type RunRecord,
  type RuntimeStatus,
} from "@/lib/api";

export function Integrations() {
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [runs, setRuns] = useState<RunRecord[]>([]);
  const [runtime, setRuntime] = useState<RuntimeStatus | null>(null);

  useEffect(() => {
    let alive = true;
    (async () => {
      const [h, r, rt] = await Promise.all([
        fetchHealth(),
        fetchRuns(),
        fetchRuntimeStatus(),
      ]);
      if (!alive) return;
      setHealth(h);
      setRuns(r);
      setRuntime(rt);
    })();
    return () => {
      alive = false;
    };
  }, []);

  const ok = health?.status === "ok";

  return (
    <div className="mx-auto max-w-3xl space-y-8">
      <h1 className="text-2xl font-bold text-ink dark:text-goldNight-bright">服务集成</h1>

      <p className="text-sm text-ink-muted">
        本页展示当前与 <code className="text-ink">uniflo serve</code> 的实际连接状态、运行时配置摘要与 Run 记录数量。
      </p>

      <section className="rounded-2xl border border-surface-border bg-white p-5 panel-night">
        <h2 className="text-lg font-semibold text-ink dark:text-goldNight-bright">运行时与 MCP</h2>
        {runtime ? (
          <ul className="mt-3 space-y-2 text-sm text-ink dark:text-onDark">
            <li>
              <span className="text-ink-muted">MCP 已连接：</span>{" "}
              <span className={runtime.mcp_connected ? "font-medium text-success" : "font-medium text-warn"}>
                {runtime.mcp_connected ? "是" : "否"}
              </span>
            </li>
            <li>
              <span className="text-ink-muted">MCP 服务器（配置名）：</span>{" "}
              {runtime.mcp_servers.length > 0 ? (
                <span className="font-mono text-xs">{runtime.mcp_servers.join(", ")}</span>
              ) : (
                <span className="text-ink-muted">无</span>
              )}
            </li>
            <li>
              <span className="text-ink-muted">restrict_to_workspace：</span>{" "}
              {runtime.restrict_to_workspace ? "是" : "否"}
            </li>
            <li className="break-all">
              <span className="text-ink-muted">配置文件路径：</span>{" "}
              {runtime.config_path ? (
                <code className="text-xs">{runtime.config_path}</code>
              ) : (
                "—"
              )}
            </li>
            <li>
              <span className="text-ink-muted">额外挂载根（UNIFLO_WEB_EXTRA_ROOTS）：</span>{" "}
              已配置 {runtime.extra_storage_roots_configured} 项 · 当前可用 {runtime.extra_storage_roots_active}{" "}
              项
            </li>
          </ul>
        ) : (
          <p className="mt-3 text-sm text-warn">
            无法读取 <code className="rounded bg-surface-card px-1">GET /api/runtime/status</code>（请确认后端已更新并启动{" "}
            <code className="rounded bg-surface-card px-1">uniflo serve</code>）。
          </p>
        )}
      </section>

      <section className="rounded-2xl border border-surface-border bg-white p-5 panel-night">
        <h2 className="text-lg font-semibold text-ink dark:text-goldNight-bright">API 状态</h2>
        {ok ? (
          <ul className="mt-3 space-y-2 text-sm text-ink dark:text-onDark">
            <li>
              <span className="text-ink-muted">健康检查：</span>{" "}
              <span className="font-medium text-success">正常</span>
            </li>
            <li>
              <span className="text-ink-muted">模型：</span> {health?.model ?? "—"}
            </li>
            <li className="break-all">
              <span className="text-ink-muted">工作区：</span> {health?.workspace ?? "—"}
            </li>
          </ul>
        ) : (
          <p className="mt-3 text-sm text-warn">
            无法连接后端。请确认已启动 <code className="rounded bg-surface-card px-1">uniflo serve</code>。
          </p>
        )}
      </section>

      <section className="rounded-2xl border border-surface-border bg-white p-5 panel-night">
        <h2 className="text-lg font-semibold text-ink dark:text-goldNight-bright">Run 记录</h2>
        <p className="mt-2 text-sm text-ink-muted">
          数据来自 <code className="text-ink">GET /api/runs</code>（工作区内持久化的运行历史）。
        </p>
        <p className="mt-3 text-2xl font-bold text-brand">{runs.length}</p>
        <p className="text-xs text-ink-muted">条记录</p>
      </section>
    </div>
  );
}
