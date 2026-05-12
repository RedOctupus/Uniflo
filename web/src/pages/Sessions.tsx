import { useCallback, useEffect, useState } from "react";
import { Link, useOutletContext } from "react-router-dom";

import { useAuth } from "@/context/AuthContext";
import { dbmsListSessions } from "@/lib/api";
import type { DbmsSessionRow } from "@/types/dbms";

type ToastFn = (m: string, t?: "ok" | "err" | "info") => void;

export function Sessions() {
  const { token } = useAuth();
  const { toast } = useOutletContext<{ toast: ToastFn }>();
  const [items, setItems] = useState<DbmsSessionRow[]>([]);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    if (!token) return;
    setBusy(true);
    try {
      const data = await dbmsListSessions(token, 1, 50);
      setItems(data.items);
    } catch (e) {
      toast(e instanceof Error ? e.message : "加载失败", "err");
    } finally {
      setBusy(false);
    }
  }, [token, toast]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!token) {
    return <p className="text-sm text-ink-muted">请先登录 DBMS。</p>;
  }

  return (
    <section className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-lg font-semibold text-ink dark:text-white">聊天会话（PG）</h2>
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
              <th className="px-3 py-2">会话 ID</th>
              <th className="px-3 py-2">模型</th>
              <th className="px-3 py-2">外部键</th>
              <th className="px-3 py-2">更新</th>
            </tr>
          </thead>
          <tbody>
            {items.map((s) => (
              <tr key={s.session_id} className="border-t border-surface-border">
                <td className="px-3 py-2">
                  <Link className="text-brand hover:underline" to={`/settings/sessions/${s.session_id}`}>
                    {s.session_id.slice(0, 8)}…
                  </Link>
                </td>
                <td className="px-3 py-2">{s.model ?? "—"}</td>
                <td className="max-w-[180px] truncate px-3 py-2 text-ink-muted" title={s.external_session_key ?? ""}>
                  {s.external_session_key ?? "—"}
                </td>
                <td className="px-3 py-2 text-ink-muted">{s.updated_at ?? ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {items.length === 0 ? <p className="p-4 text-sm text-ink-muted">暂无会话记录（需开启聊天 PG 落库并已登录对话）。</p> : null}
      </div>
    </section>
  );
}
