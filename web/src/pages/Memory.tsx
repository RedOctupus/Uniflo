import { useEffect, useState } from "react";
import { useAppState, type MemoryKey } from "@/context/AppState";
import { Toggle } from "@/components/Toggle";
import { useSettingsOutlet } from "@/hooks/useSettingsOutlet";
import {
  clearVoiceCorrectionMemory,
  ensureVoiceCorrectionsLoaded,
  invalidateVoiceCorrectionsCache,
  listVoiceCorrectionPairs,
} from "@/lib/voiceCorrectionMemory";

function formatVoicePairTime(ts: number): string {
  try {
    const d = new Date(ts);
    if (Number.isNaN(d.getTime())) return "";
    return d.toLocaleString(undefined, { dateStyle: "short", timeStyle: "short" });
  } catch {
    return "";
  }
}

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
    desc: "语音纠正对照写入运行时工作区 memory/VOICE_CORRECTIONS.md（通过 uniflo serve）；离线时暂存浏览器本地",
  },
];

export function Memory() {
  const { toast } = useSettingsOutlet();
  const { memorySwitches, setMemorySwitch, clearAllMemorySwitches } = useAppState();
  const [, setVoiceMemoryTick] = useState(0);
  const voicePairs = listVoiceCorrectionPairs();
  const voiceCorrectionCount = voicePairs.length;

  useEffect(() => {
    void ensureVoiceCorrectionsLoaded().then(
      () => setVoiceMemoryTick((n) => n + 1),
      () => setVoiceMemoryTick((n) => n + 1),
    );
  }, []);

  return (
    <div className="mx-auto max-w-3xl space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-uniflo-metal">记忆管理</h1>
        <p className="mt-1 text-sm text-ink-muted">
          以下为浏览器本地偏好，供后续与 Agent 记忆服务对接时使用；当前不展示模拟条目列表。
        </p>
      </div>

      <section>
        <h2 className="mb-3 text-lg font-semibold text-uniflo-metal">记忆开关</h2>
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
        <h2 className="mb-3 text-lg font-semibold text-uniflo-metal">语音纠正条目</h2>
        <div className="overflow-hidden rounded-2xl border border-brand/40 bg-cream dark:border-goldNight-muted/50 dark:bg-night-elevated">
          <div className="flex flex-wrap items-start justify-between gap-3 border-b border-brand/15 p-4 dark:border-goldNight-muted/25">
            <p className="min-w-0 flex-1 text-sm text-ink-muted">
              共{" "}
              <span className="font-semibold text-ink dark:text-goldNight-bright">{voiceCorrectionCount}</span>{" "}
              条「识别稿 → 发送稿」对照（上限约 180）；与服务端运行时目录下的{" "}
              <code className="rounded-xs bg-surface-card px-1 font-mono text-[11px] dark:bg-night-soft">
                memory/VOICE_CORRECTIONS.md
              </code>{" "}
              同步，列表按最近更新时间排序。
            </p>
            <div className="flex shrink-0 flex-wrap items-center justify-end gap-2">
              <button
                type="button"
                className="rounded-xl border border-brand/45 px-4 py-2 text-sm font-medium text-brand transition hover:bg-brand/[0.08] dark:border-brand/35 dark:text-brand dark:hover:bg-brand/[0.12]"
                onClick={() => {
                  invalidateVoiceCorrectionsCache();
                  void ensureVoiceCorrectionsLoaded()
                    .then(() => {
                      setVoiceMemoryTick((n) => n + 1);
                      const n = listVoiceCorrectionPairs().length;
                      toast(
                        n > 0
                          ? `已从服务端同步 ${n} 条语音纠正`
                          : "服务端返回 0 条。若你未点过清除，请确认 uniflo serve 使用的运行时目录中有 memory/VOICE_CORRECTIONS.md",
                        n > 0 ? "ok" : "info",
                      );
                    })
                    .catch((e) => {
                      const msg = e instanceof Error ? e.message : String(e);
                      toast(`同步失败（请确认已运行 uniflo serve）：${msg}`, "err");
                    });
                }}
              >
                从服务端同步
              </button>
              <button
                type="button"
                className="rounded-xl border border-surface-border px-4 py-2 text-sm font-medium text-ink transition hover:bg-surface-card disabled:opacity-40 dark:border-night-border dark:text-onDark dark:hover:bg-night-soft"
                disabled={voiceCorrectionCount === 0}
                onClick={() => {
                  if (!window.confirm("清除运行时工作区 memory/VOICE_CORRECTIONS.md 中的全部语音纠正对照？"))
                    return;
                  void clearVoiceCorrectionMemory()
                    .then(() => {
                      setVoiceMemoryTick((n) => n + 1);
                      toast("已清除语音纠正记忆", "ok");
                    })
                    .catch((e) => {
                      const msg = e instanceof Error ? e.message : String(e);
                      toast(`清除失败：${msg}`, "err");
                    });
                }}
              >
                清除语音纠正记忆
              </button>
            </div>
          </div>
          {voiceCorrectionCount === 0 ? (
            <div className="space-y-2 px-4 py-10 text-center text-sm text-ink-muted">
              <p>
                暂无记录。在 AI Home 或工作区助手中：语音识别完成后若你改过输入框里的文字再发送，成功后会记入磁盘上的{" "}
                <code className="rounded-xs bg-surface-card px-1 font-mono text-[11px] dark:bg-night-soft">
                  memory/VOICE_CORRECTIONS.md
                </code>
                。
              </p>
              <p className="text-xs">
                若你曾离线打开本页或接口暂时失败，界面可能误显示为空：请点击上方「从服务端同步」。数据默认在{" "}
                <code className="rounded-xs bg-surface-card px-1 font-mono text-[11px] dark:bg-night-soft">
                  ~/.uniflo/workspace/memory/VOICE_CORRECTIONS.md
                </code>
                （与 <code className="rounded-xs px-1 font-mono text-[11px]">GET /health</code>{" "}
                返回的 workspace 一致）。
              </p>
            </div>
          ) : (
            <ul className="max-h-[min(26rem,55vh)] divide-y divide-brand/10 overflow-y-auto dark:divide-goldNight-muted/20">
              {voicePairs.map((p, i) => {
                const when = formatVoicePairTime(p.ts);
                return (
                <li key={`${p.ts}-${p.raw.slice(0, 24)}-${i}`} className="px-4 py-3.5">
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <span className="text-[11px] font-medium uppercase tracking-wide text-ink-muted">
                      条目 {i + 1}
                    </span>
                    <span className="text-[11px] text-ink-muted">
                      强化 {p.hits} 次
                      {when ? ` · ${when}` : ""}
                    </span>
                  </div>
                  <div className="mt-2 space-y-2 text-[13px] leading-relaxed">
                    <div>
                      <span className="text-[11px] font-medium text-caption dark:text-onDark/55">识别稿</span>
                      <p className="mt-0.5 whitespace-pre-wrap break-words text-ink dark:text-onDark">{p.raw}</p>
                    </div>
                    <div className="text-center text-caption dark:text-onDark/45">↓</div>
                    <div>
                      <span className="text-[11px] font-medium text-caption dark:text-onDark/55">发送稿</span>
                      <p className="mt-0.5 whitespace-pre-wrap break-words font-medium text-ink dark:text-goldNight-bright">
                        {p.corrected}
                      </p>
                    </div>
                  </div>
                </li>
              );})}
            </ul>
          )}
        </div>
      </section>

      <section>
        <h2 className="mb-3 text-lg font-semibold text-uniflo-metal">已记住的习惯</h2>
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
