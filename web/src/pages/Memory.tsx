import { useState } from "react";
import { useAppState, type MemoryKey } from "@/context/AppState";
import { Toggle } from "@/components/Toggle";

const HABITS = [
  {
    text: "Opens 'Weekly Report' every Friday afternoon",
    meta: "Remembered 12 times · Last updated 2026-04-24",
  },
  {
    text: "Moves travel photos into Family/Travel automatically",
    meta: "Remembered 6 times · Last updated 2026-04-18",
  },
];

const SWITCH_ROWS: { key: MemoryKey; title: string; desc: string }[] = [
  {
    key: "behavior",
    title: "Behavior",
    desc: "Remembers file open frequency, time patterns & habits",
  },
  {
    key: "fileLinks",
    title: "File Links",
    desc: "Remembers which files are often opened together",
  },
  {
    key: "sortPreference",
    title: "Sort Preference",
    desc: "Remembers your manual sorting logic",
  },
  {
    key: "searchHabits",
    title: "Search Habits",
    desc: "Remembers your common search terms & patterns",
  },
  {
    key: "editPreference",
    title: "Edit Preference",
    desc: "Remembers if you prefer overwrite or keep both",
  },
];

export function Memory({ toast }: { toast: (m: string, t?: "ok" | "err" | "info") => void }) {
  const { memorySwitches, setMemorySwitch } = useAppState();
  const [habits, setHabits] = useState(HABITS);

  return (
    <div className="mx-auto max-w-3xl space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-ink dark:text-white">Memory Management</h1>
        <p className="mt-1 text-sm text-ink-muted">
          AI remembers habits & links. View, edit or delete them.
        </p>
      </div>

      <section>
        <h2 className="mb-3 text-lg font-semibold text-ink dark:text-white">Memory Switches</h2>
        <div className="space-y-3">
          {SWITCH_ROWS.map((row) => (
            <div
              key={row.key}
              className="flex items-center justify-between gap-4 rounded-2xl border border-surface-border bg-white p-4 dark:bg-ink"
            >
              <div>
                <p className="font-medium text-ink dark:text-white">{row.title}</p>
                <p className="text-xs text-ink-muted">{row.desc}</p>
              </div>
              <Toggle
                checked={memorySwitches[row.key]}
                onChange={(v) => setMemorySwitch(row.key, v)}
                ariaLabel={row.title}
              />
            </div>
          ))}
        </div>
      </section>

      <section>
        <h2 className="mb-3 text-lg font-semibold text-ink dark:text-white">Remembered Habits</h2>
        <div className="space-y-3">
          {habits.map((h, i) => (
            <div
              key={i}
              className="flex flex-wrap items-start justify-between gap-3 rounded-2xl border border-surface-border bg-surface-card/60 p-4"
            >
              <div className="flex gap-3">
                <span className="text-brand">◇</span>
                <div>
                  <p className="font-medium text-ink dark:text-white">{h.text}</p>
                  <p className="text-xs text-ink-muted">{h.meta}</p>
                </div>
              </div>
              <div className="flex gap-3 text-sm font-semibold">
                <button
                  type="button"
                  className="text-brand hover:underline"
                  onClick={() => toast("演示：编辑习惯", "info")}
                >
                  Edit
                </button>
                <button
                  type="button"
                  className="text-danger hover:underline"
                  onClick={() => {
                    setHabits((prev) => prev.filter((_, j) => j !== i));
                    toast("已删除该条记忆（前端演示）", "ok");
                  }}
                >
                  Delete
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>

      <div className="rounded-2xl border-2 border-danger/40 bg-danger/5 p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <span className="text-danger">◇</span>
            <p className="text-sm font-semibold text-danger">Clear All Memory (cannot be undone)</p>
          </div>
          <button
            type="button"
            className="rounded-xl bg-danger px-4 py-2 text-sm font-semibold text-white hover:opacity-90"
            onClick={() => {
              if (!window.confirm("确定清除所有记忆？此操作不可撤销。")) return;
              toast("演示：已请求清除（需后端 API）", "err");
            }}
          >
            Clear
          </button>
        </div>
      </div>
    </div>
  );
}
