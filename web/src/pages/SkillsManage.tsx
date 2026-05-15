import { useCallback, useEffect, useState } from "react";
import {
  createSecondLevelSkill,
  deleteSecondLevelSkill,
  fetchSecondLevelSkill,
  fetchSecondLevelSkills,
  patchSecondLevelSkill,
} from "@/lib/api";
import type { SecondLevelSkillMeta } from "@/types/secondLevelSkill";
import { useSettingsOutlet } from "@/hooks/useSettingsOutlet";

type ModalMode = "create" | "edit" | null;

export function SkillsManage() {
  const { toast } = useSettingsOutlet();
  const [rows, setRows] = useState<SecondLevelSkillMeta[]>([]);
  const [loading, setLoading] = useState(true);
  const [modal, setModal] = useState<ModalMode>(null);
  const [editId, setEditId] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [content, setContent] = useState("");
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await fetchSecondLevelSkills();
      setRows(data ?? []);
      if (!data) toast("加载技能列表失败", "err");
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    void load();
  }, [load]);

  const openCreate = () => {
    setEditId(null);
    setName("");
    setDescription("");
    setContent("");
    setModal("create");
  };

  const openEdit = async (id: string) => {
    setEditId(id);
    setModal("edit");
    setName("");
    setDescription("");
    setContent("");
    const d = await fetchSecondLevelSkill(id);
    if (!d) {
      toast("读取技能失败", "err");
      setModal(null);
      return;
    }
    setName(d.metadata.name || "");
    setDescription(d.metadata.description || "");
    setContent(d.content || "");
  };

  const closeModal = () => {
    setModal(null);
    setEditId(null);
  };

  const onSaveCreate = async () => {
    if (!name.trim()) {
      toast("请填写名称", "err");
      return;
    }
    setSaving(true);
    try {
      const m = await createSecondLevelSkill({
        name: name.trim(),
        description: description.trim() || undefined,
        content: content.trim() || undefined,
      });
      if (m) {
        toast("已创建", "ok");
        closeModal();
        void load();
      } else toast("创建失败", "err");
    } finally {
      setSaving(false);
    }
  };

  const onSaveEdit = async () => {
    if (!editId) return;
    if (!name.trim()) {
      toast("请填写名称", "err");
      return;
    }
    setSaving(true);
    try {
      const m = await patchSecondLevelSkill(editId, {
        name: name.trim(),
        description: description,
        content: content,
      });
      if (m) {
        toast("已保存", "ok");
        closeModal();
        void load();
      } else toast("保存失败", "err");
    } finally {
      setSaving(false);
    }
  };

  const onDelete = async (id: string, title: string) => {
    if (!window.confirm(`确定删除「${title}」(${id})？此操作不可恢复。`)) return;
    const ok = await deleteSecondLevelSkill(id);
    if (ok) {
      toast("已删除", "ok");
      void load();
    } else toast("删除失败", "err");
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-lg font-semibold text-ink dark:text-white">二级技能</h2>
          <p className="text-sm text-ink-muted">
            管理工作区 <code className="rounded bg-black/5 px-1 dark:bg-white/10">skills/second_level/</code>{" "}
            下的生成技能：新建、编辑 SKILL.md、删除。
          </p>
        </div>
        <button
          type="button"
          onClick={() => openCreate()}
          className="rounded-xl border border-brand bg-brand/10 px-4 py-2 text-sm font-medium text-brand hover:bg-brand/20 dark:text-white"
        >
          新建技能
        </button>
      </div>

      <div className="overflow-hidden rounded-2xl border border-surface-border bg-white dark:bg-ink">
        {loading ? (
          <div className="p-8 text-center text-sm text-ink-muted">加载中…</div>
        ) : rows.length === 0 ? (
          <div className="p-8 text-center text-sm text-ink-muted">暂无二级技能，点击「新建技能」添加。</div>
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="border-b border-surface-border bg-surface-muted/50 text-ink-muted">
              <tr>
                <th className="px-4 py-3 font-medium">名称</th>
                <th className="hidden px-4 py-3 font-medium md:table-cell">ID</th>
                <th className="hidden px-4 py-3 font-medium lg:table-cell">描述</th>
                <th className="w-40 px-4 py-3 font-medium">操作</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-surface-border">
              {rows.map((r) => (
                <tr key={r.id}>
                  <td className="px-4 py-3 font-medium text-ink dark:text-white">{r.name}</td>
                  <td className="hidden px-4 py-3 font-mono text-xs text-ink-muted md:table-cell">{r.id}</td>
                  <td className="hidden max-w-md truncate px-4 py-3 text-ink-muted lg:table-cell">
                    {r.description || "—"}
                  </td>
                  <td className="space-x-2 px-4 py-3">
                    <button
                      type="button"
                      className="text-brand hover:underline"
                      onClick={() => void openEdit(r.id)}
                    >
                      编辑
                    </button>
                    <button
                      type="button"
                      className="text-red-600 hover:underline dark:text-red-400"
                      onClick={() => void onDelete(r.id, r.name)}
                    >
                      删除
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {modal ? (
        <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 p-4 sm:items-center">
          <div className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-2xl border border-surface-border bg-white p-5 shadow-xl dark:bg-ink">
            <h3 className="text-lg font-semibold text-ink dark:text-white">
              {modal === "create" ? "新建二级技能" : "编辑二级技能"}
            </h3>
            <div className="mt-4 space-y-3">
              <label className="block text-sm">
                <span className="text-ink-muted">名称</span>
                <input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-surface-border bg-white px-3 py-2 text-ink dark:bg-night-soft dark:text-onDark"
                />
              </label>
              <label className="block text-sm">
                <span className="text-ink-muted">描述</span>
                <textarea
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  rows={2}
                  className="mt-1 w-full rounded-xl border border-surface-border bg-white px-3 py-2 text-ink dark:bg-night-soft dark:text-onDark"
                />
              </label>
              <label className="block text-sm">
                <span className="text-ink-muted">SKILL.md 全文</span>
                <textarea
                  value={content}
                  onChange={(e) => setContent(e.target.value)}
                  rows={12}
                  className="mt-1 w-full rounded-xl border border-surface-border bg-white px-3 py-2 font-mono text-xs text-ink dark:bg-night-soft dark:text-onDark"
                />
              </label>
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={closeModal}
                className="rounded-xl border border-surface-border px-4 py-2 text-sm text-ink-muted"
              >
                取消
              </button>
              <button
                type="button"
                disabled={saving}
                onClick={() => void (modal === "create" ? onSaveCreate() : onSaveEdit())}
                className="rounded-xl border border-brand bg-brand/10 px-4 py-2 text-sm font-medium text-brand disabled:opacity-50 dark:text-white"
              >
                {saving ? "保存中…" : "保存"}
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
