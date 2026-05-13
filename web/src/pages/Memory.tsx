import { useAppState, type MemoryKey } from "@/context/AppState";
import { Toggle } from "@/components/Toggle";
import { useSettingsOutlet } from "@/hooks/useSettingsOutlet";

const SWITCH_ROWS: { key: MemoryKey; title: string; desc: string }[] = [
  {
    key: "behavior",
    title: "行为",
    desc: "记录打开频率、时间习惯等（偏好开关，仅存本机）",
  },
  {
    key: "fileLinks",
    title: "文件关联",
    desc: "记录经常一起打开的文件",
  },
  {
    key: "sortPreference",
    title: "排序偏好",
    desc: "记住你手动排序的习惯",
  },
  {
    key: "searchHabits",
    title: "搜索习惯",
    desc: "常见搜索词与模式",
  },
  {
    key: "editPreference",
    title: "编辑偏好",
    desc: "覆盖或保留副本等偏好",
  },
];

const MEMORY_ROW =
  "typeless-row flex items-center justify-between gap-4 px-4 py-3.5";

export function Memory() {
  const { toast } = useSettingsOutlet();
  const { memorySwitches, setMemorySwitch, clearAllMemorySwitches } = useAppState();

  return (
    <div className="space-y-5">
      <header className="typeless-panel p-5 md:p-6">
        <p className="typeless-kicker">Memories</p>
        <h1 className="typeless-heading mt-1 text-[32px] md:text-[38px]">记忆管理</h1>
        <p className="typeless-muted mt-2 max-w-2xl text-sm leading-6">
          以下为浏览器本地偏好，供后续与 Agent 记忆服务对接时使用；当前不展示模拟条目列表。
        </p>
      </header>

      <section className="typeless-panel p-5 md:p-6">
        <h2 className="typeless-heading text-[28px]">记忆开关</h2>
        <div className="space-y-3">
          {SWITCH_ROWS.map((row) => (
            <div
              key={row.key}
              className={MEMORY_ROW}
            >
              <div>
                <p className="font-medium text-ink dark:text-onDark">{row.title}</p>
                <p className="typeless-muted text-xs">{row.desc}</p>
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

      <section className="typeless-panel p-5 md:p-6">
        <h2 className="typeless-heading text-[28px]">已记住的习惯</h2>
        <p className="typeless-panel-soft typeless-muted mt-3 border-dashed px-4 py-8 text-center text-sm">
          无服务端同步条目。请在 <strong className="text-ink dark:text-onDark">AI Home</strong>{" "}
          通过对话让 Agent 使用记忆相关能力；此处仅保留开关状态。
        </p>
      </section>

      <div className="typeless-danger rounded-2xl p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <span className="text-danger">◇</span>
            <p className="text-sm font-semibold text-danger">关闭全部记忆类开关</p>
          </div>
          <button
            type="button"
            className="rounded-lg bg-danger px-4 py-2 text-sm font-semibold text-white transition hover:opacity-90 active:scale-[0.98]"
            onClick={() => {
              if (!window.confirm("将所有记忆开关设为关闭？")) return;
              clearAllMemorySwitches();
              toast("已关闭全部记忆开关", "ok");
            }}
          >
            全部关闭
          </button>
        </div>
      </div>
    </div>
  );
}
