import { useState } from "react";
import { useAppState, type MemoryKey } from "@/context/AppState";
import { Toggle } from "@/components/Toggle";
import { useSettingsOutlet } from "@/hooks/useSettingsOutlet";
import { clearVoiceCorrectionMemory, listVoiceCorrectionPairs } from "@/lib/voiceCorrectionMemory";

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
  {
    key: "voiceCorrections",
    title: "语音纠正记忆",
    desc: "记住语音识别完成后你在输入框里手动改成并成功发送的对照，用于下一轮识别结束时的纠错模型参考（仅存本机）",
  },
];

export function Memory() {
  const { toast } = useSettingsOutlet();
  const { memorySwitches, setMemorySwitch, clearAllMemorySwitches } = useAppState();
  const [, setVoiceMemoryTick] = useState(0);
  const voiceCorrectionCount = listVoiceCorrectionPairs().length;

  return (
    <div className="mx-auto max-w-3xl space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-ink dark:text-goldNight-bright">记忆管理</h1>
        <p className="mt-1 text-sm text-ink-muted">
          以下为浏览器本地偏好，供后续与 Agent 记忆服务对接时使用；当前不展示模拟条目列表。
        </p>
      </div>

      <section>
        <h2 className="mb-3 text-lg font-semibold text-ink dark:text-goldNight-bright">记忆开关</h2>
        <div className="space-y-3">
          {SWITCH_ROWS.map((row) => (
            <div
              key={row.key}
              className="flex items-center justify-between gap-4 rounded-2xl border border-brand/40 bg-cream p-4 dark:border-goldNight-muted/50 dark:bg-night-elevated"
            >
              <div>
                <p className="font-medium text-ink dark:text-goldNight-bright">{row.title}</p>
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
        <h2 className="mb-3 text-lg font-semibold text-ink dark:text-goldNight-bright">语音纠正条目</h2>
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-brand/40 bg-cream p-4 dark:border-goldNight-muted/50 dark:bg-night-elevated">
          <p className="text-sm text-ink-muted">
            当前浏览器已保存{" "}
            <span className="font-semibold text-ink dark:text-goldNight-bright">{voiceCorrectionCount}</span>{" "}
            条「识别稿 → 发送稿」对照（上限约 180 条，新的覆盖旧的）。
          </p>
          <button
            type="button"
            className="rounded-xl border border-surface-border px-4 py-2 text-sm font-medium text-ink transition hover:bg-surface-card dark:border-night-border dark:text-onDark dark:hover:bg-night-soft"
            disabled={voiceCorrectionCount === 0}
            onClick={() => {
              if (!window.confirm("清除本机保存的全部语音纠正对照？")) return;
              clearVoiceCorrectionMemory();
              setVoiceMemoryTick((n) => n + 1);
              toast("已清除语音纠正记忆", "ok");
            }}
          >
            清除语音纠正记忆
          </button>
        </div>
      </section>

      <section>
        <h2 className="mb-3 text-lg font-semibold text-ink dark:text-goldNight-bright">已记住的习惯</h2>
        <p className="rounded-xl border border-dashed border-surface-border bg-surface-card px-4 py-8 text-center text-sm text-ink-muted dark:border-night-border dark:bg-night-soft">
          无服务端同步条目。请在 <strong className="text-ink dark:text-goldNight-bright">AI Home</strong>{" "}
          通过对话让 Agent 使用记忆相关能力；此处仅保留开关状态。
        </p>
      </section>

      <div className="rounded-2xl border-2 border-danger/40 bg-danger/5 p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <span className="text-danger">◇</span>
            <p className="text-sm font-semibold text-danger">关闭全部记忆类开关</p>
          </div>
          <button
            type="button"
            className="rounded-xl bg-danger px-4 py-2 text-sm font-semibold text-white hover:opacity-90"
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
