import { useCallback, useEffect, useState } from "react";
import { Link, useOutletContext, useParams } from "react-router-dom";

import { useAuth } from "@/context/AuthContext";
import { dbmsGetSession, dbmsListSessionRuns } from "@/lib/api";
import type { DbmsChatRunRow, DbmsSessionRow } from "@/types/dbms";

type ToastFn = (m: string, t?: "ok" | "err" | "info") => void;

export function SessionDetail() {
  const { sessionId } = useParams<{ sessionId: string }>();
  const { token } = useAuth();
  const { toast } = useOutletContext<{ toast: ToastFn }>();
  const [sess, setSess] = useState<DbmsSessionRow | null>(null);
  const [runs, setRuns] = useState<DbmsChatRunRow[]>([]);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    if (!token || !sessionId) return;
    setBusy(true);
    try {
      const [s, r] = await Promise.all([
        dbmsGetSession(token, sessionId),
        dbmsListSessionRuns(token, sessionId, 1, 50),
      ]);
      setSess(s);
      setRuns(r.items);
    } catch (e) {
      toast(e instanceof Error ? e.message : "加载失败", "err");
    } finally {
      setBusy(false);
    }
  }, [token, sessionId, toast]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!token) {
    return <p className="text-sm text-ink-muted">请先登录 DBMS。</p>;
  }
  if (!sessionId) {
    return <p className="text-sm text-ink-muted">缺少会话 ID。</p>;
  }

  return (
    <section className="space-y-6">
      <p>
        <Link to="/settings/sessions" className="text-sm text-brand hover:underline">
          ← 返回会话列表
        </Link>
      </p>
      {sess ? (
        <div className="rounded-2xl border border-surface-border bg-white p-4 text-sm dark:bg-ink">
          <h2 className="text-lg font-semibold text-ink dark:text-white">会话详情</h2>
          <dl className="mt-3 grid gap-2 sm:grid-cols-2">
            <div>
              <dt className="text-ink-muted">ID</dt>
              <dd className="font-mono text-xs text-ink dark:text-slate-100">{sess.session_id}</dd>
            </div>
            <div>
              <dt className="text-ink-muted">模型</dt>
              <dd>{sess.model ?? "—"}</dd>
            </div>
            <div className="sm:col-span-2">
              <dt className="text-ink-muted">外部 session 键</dt>
              <dd className="break-all">{sess.external_session_key ?? "—"}</dd>
            </div>
          </dl>
        </div>
      ) : (
        <p className="text-sm text-ink-muted">{busy ? "加载中…" : "未找到会话。"}</p>
      )}

      <div>
        <div className="mb-2 flex items-center justify-between">
          <h3 className="text-base font-semibold text-ink dark:text-white">Runs</h3>
          <button
            type="button"
            disabled={busy}
            onClick={() => void load()}
            className="text-sm text-brand hover:underline disabled:opacity-40"
          >
            刷新
          </button>
        </div>
        <div className="overflow-x-auto rounded-2xl border border-surface-border">
          <table className="min-w-full text-left text-sm">
            <thead className="bg-surface-card text-ink-muted">
              <tr>
                <th className="px-3 py-2">#</th>
                <th className="px-3 py-2">状态</th>
                <th className="px-3 py-2">耗时 ms</th>
                <th className="px-3 py-2">请求摘要</th>
                <th className="px-3 py-2">响应摘要</th>
              </tr>
            </thead>
            <tbody>
              {runs.map((r) => (
                <tr key={r.run_id} className="border-t border-surface-border">
                  <td className="px-3 py-2 font-mono text-xs">{r.run_id}</td>
                  <td className="px-3 py-2">{r.status}</td>
                  <td className="px-3 py-2">{r.duration_ms}</td>
                  <td className="max-w-xs truncate px-3 py-2 text-ink-muted" title={r.request_preview ?? ""}>
                    {r.request_preview ?? "—"}
                  </td>
                  <td className="max-w-xs truncate px-3 py-2 text-ink-muted" title={r.response_preview ?? ""}>
                    {r.response_preview ?? "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {runs.length === 0 ? <p className="p-4 text-sm text-ink-muted">暂无 Run。</p> : null}
        </div>
      </div>
    </section>
  );
}
