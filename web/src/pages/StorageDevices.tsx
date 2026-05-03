import { useCallback, useEffect, useState } from "react";
import { useOutletContext } from "react-router-dom";

import { useAuth } from "@/context/AuthContext";
import { dbmsCreateDevice, dbmsDeleteDevice, dbmsListDevices } from "@/lib/api";
import type { DbmsDeviceRow } from "@/types/dbms";

type ToastFn = (m: string, t?: "ok" | "err" | "info") => void;

export function StorageDevices() {
  const { token } = useAuth();
  const { toast } = useOutletContext<{ toast: ToastFn }>();
  const [items, setItems] = useState<DbmsDeviceRow[]>([]);
  const [busy, setBusy] = useState(false);
  const [dtype, setDtype] = useState("local");
  const [dname, setDname] = useState("");
  const [mpath, setMpath] = useState("");

  const load = useCallback(async () => {
    if (!token) return;
    setBusy(true);
    try {
      const data = await dbmsListDevices(token);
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

  const onCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setBusy(true);
    try {
      await dbmsCreateDevice(token, {
        device_type: dtype,
        device_name: dname.trim(),
        mount_path: mpath.trim(),
        is_shared: false,
      });
      setDname("");
      setMpath("");
      toast("设备已创建", "ok");
      await load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "创建失败", "err");
    } finally {
      setBusy(false);
    }
  };

  const onDelete = async (id: string) => {
    if (!token) return;
    if (!window.confirm("确定删除该设备？")) return;
    setBusy(true);
    try {
      await dbmsDeleteDevice(token, id);
      toast("已删除", "ok");
      await load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "删除失败", "err");
    } finally {
      setBusy(false);
    }
  };

  if (!token) {
    return <p className="text-sm text-ink-muted">请先登录 DBMS。</p>;
  }

  return (
    <section className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-ink dark:text-white">存储设备</h2>
        <p className="mt-1 text-sm text-ink-muted">
          设备类型受套餐 <code className="text-xs">plan_tier</code> 限制；管理员不受限。
        </p>
      </div>

      <form onSubmit={onCreate} className="max-w-lg space-y-3 rounded-2xl border border-surface-border bg-white p-4 dark:bg-ink">
        <h3 className="text-sm font-medium text-ink dark:text-slate-200">新建设备</h3>
        <div className="grid gap-2 sm:grid-cols-2">
          <label className="text-xs text-ink-muted">
            类型
            <select
              value={dtype}
              onChange={(e) => setDtype(e.target.value)}
              className="mt-1 w-full rounded-lg border border-surface-border bg-white px-2 py-1.5 dark:bg-slate-900 dark:text-white"
            >
              <option value="local">local</option>
              <option value="smb">smb</option>
              <option value="nas">nas</option>
              <option value="cloud">cloud</option>
              <option value="s3">s3</option>
              <option value="custom">custom</option>
            </select>
          </label>
          <label className="text-xs text-ink-muted">
            名称
            <input
              value={dname}
              onChange={(e) => setDname(e.target.value)}
              className="mt-1 w-full rounded-lg border border-surface-border px-2 py-1.5 dark:bg-slate-900 dark:text-white"
              required
            />
          </label>
        </div>
        <label className="block text-xs text-ink-muted">
          挂载路径 / 标识
          <input
            value={mpath}
            onChange={(e) => setMpath(e.target.value)}
            className="mt-1 w-full rounded-lg border border-surface-border px-2 py-1.5 dark:bg-slate-900 dark:text-white"
            required
          />
        </label>
        <button
          type="submit"
          disabled={busy}
          className="rounded-xl bg-brand px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
        >
          创建
        </button>
      </form>

      <div className="overflow-x-auto rounded-2xl border border-surface-border">
        <table className="min-w-full text-left text-sm">
          <thead className="bg-surface-card text-ink-muted">
            <tr>
              <th className="px-3 py-2">名称</th>
              <th className="px-3 py-2">类型</th>
              <th className="px-3 py-2">路径</th>
              <th className="px-3 py-2">共享</th>
              <th className="px-3 py-2" />
            </tr>
          </thead>
          <tbody>
            {items.map((d) => (
              <tr key={d.device_id} className="border-t border-surface-border">
                <td className="px-3 py-2 text-ink dark:text-slate-100">{d.device_name}</td>
                <td className="px-3 py-2">{d.device_type}</td>
                <td className="max-w-xs truncate px-3 py-2 text-ink-muted" title={d.mount_path}>
                  {d.mount_path}
                </td>
                <td className="px-3 py-2">{d.is_shared ? "是" : "否"}</td>
                <td className="px-3 py-2 text-right">
                  <button
                    type="button"
                    className="text-warn hover:underline disabled:opacity-40"
                    disabled={busy}
                    onClick={() => void onDelete(d.device_id)}
                  >
                    删除
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {items.length === 0 ? <p className="p-4 text-sm text-ink-muted">暂无设备。</p> : null}
      </div>
    </section>
  );
}
