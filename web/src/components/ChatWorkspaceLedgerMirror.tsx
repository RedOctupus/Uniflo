import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { fetchWorkspaceLedger, type WorkspaceLedger } from "@/lib/api";
import {
  dedupeLedgerResultRefsMirror,
  ledgerLatestRunCaption,
  ledgerNextStepLines,
  ledgerResultPreviewLine,
  ledgerRunStatusLabel,
  ledgerTodoProgress,
} from "@/lib/workspaceLedgerMirrorUtils";

type Props = {
  workspaceId: string;
  /** 每完成一轮助手回复 +1，强制与后台台账重新对齐 */
  refreshKey: number;
};

/**
 * 主对话区内嵌：与 `/workspace` 总览同源（同一 ledger API）、同一计数与摘要逻辑。
 */
export function ChatWorkspaceLedgerMirror({ workspaceId, refreshKey }: Props) {
  const [ledger, setLedger] = useState<WorkspaceLedger | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let cancelled = false;
    const wid = workspaceId.trim();
    if (!wid) {
      setLedger(null);
      return;
    }
    setLoading(true);
    void (async () => {
      const data = await fetchWorkspaceLedger(wid);
      if (cancelled) return;
      setLedger(data);
      setLoading(false);
    })();
    return () => {
      cancelled = true;
    };
  }, [workspaceId, refreshKey]);

  const wid = workspaceId.trim();
  if (!wid) return null;

  const progress = ledger ? ledgerTodoProgress(ledger.todos) : { done: 0, total: 0 };
  const recommended = ledger?.recommended_context_refs.length ?? "…";
  const confirmed = ledger?.confirmed_context_refs.length ?? "…";
  const latestRun = ledger?.runs[0]?.run;
  const runStatusDisplay = ledger
    ? latestRun?.status
      ? ledgerRunStatusLabel(latestRun.status)
      : "—"
    : "…";
  const runHintDisplay =
    loading && !ledger ? "…" : ledger ? ledgerLatestRunCaption(ledger) : "暂无";

  const resultLines = ledger
    ? dedupeLedgerResultRefsMirror(ledger.result_refs)
        .slice(0, 4)
        .map((r) => ledgerResultPreviewLine(r))
    : [];
  const nextLines = ledger ? ledgerNextStepLines(ledger) : [];

  return (
    <div className="mb-4 rounded-panel border border-brand/35 bg-brand/[0.06] px-4 py-3 dark:border-brand/35 dark:bg-brand/[0.08]">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-brand dark:text-brand">
            与工作台一致
          </p>
          <p className="mt-0.5 text-[11px] text-caption dark:text-onDark/65">
            以下数字与摘要来自同一台账接口，与您在工作区「总览」看到的一致。
          </p>
        </div>
        <Link
          to={`/workspace?ws=${encodeURIComponent(wid)}`}
          className="shrink-0 rounded-btn border border-brand/40 px-3 py-1 text-center text-[11px] font-medium text-brand transition hover:bg-brand/[0.1] dark:text-brand"
        >
          打开工作台
        </Link>
      </div>

      <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
        <MetricMini label="待参考（未确认）" value={String(recommended)} busy={loading} />
        <MetricMini label="已采用上下文" value={String(confirmed)} busy={loading} />
        <MetricMini
          label="Todos"
          value={ledger ? `${progress.done}/${progress.total}` : loading ? "…" : "—"}
          busy={loading}
        />
        <div className="rounded-btn border border-warmBorder bg-cream px-3 py-2 dark:border-night-border dark:bg-night-soft">
          <p className="text-[10px] font-medium uppercase tracking-wide text-caption dark:text-onDark/55">
            最近 Run
          </p>
          <p className="mt-1 text-lg font-semibold leading-none text-charcoal dark:text-onDark">{runStatusDisplay}</p>
          <p className="mt-1 text-[10px] text-caption dark:text-onDark/50">{runHintDisplay}</p>
        </div>
      </div>

      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <div className="rounded-btn border border-warmBorder bg-cream px-3 py-2 dark:border-night-border dark:bg-night-soft">
          <p className="text-[11px] font-semibold text-charcoal dark:text-onDark">下一步</p>
          <ul className="mt-2 list-disc space-y-1 pl-4 text-[11px] text-caption dark:text-onDark/70">
            {loading ? (
              <li>载入中…</li>
            ) : (
              nextLines.map((line, i) => (
                <li key={i} className="leading-snug">
                  {line}
                </li>
              ))
            )}
          </ul>
        </div>
        <div className="rounded-btn border border-warmBorder bg-cream px-3 py-2 dark:border-night-border dark:bg-night-soft">
          <p className="text-[11px] font-semibold text-charcoal dark:text-onDark">结果（台账）</p>
          {loading ? (
            <p className="mt-2 text-[11px] text-caption dark:text-onDark/55">载入中…</p>
          ) : resultLines.length === 0 ? (
            <p className="mt-2 text-[11px] text-caption dark:text-onDark/55">暂无结果引用。</p>
          ) : (
            <ul className="mt-2 space-y-1.5 text-[11px] text-caption dark:text-onDark/75">
              {resultLines.map((line, i) => (
                <li key={i} className="break-words leading-snug">
                  {line}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}

function MetricMini({ label, value, busy }: { label: string; value: string; busy: boolean }) {
  return (
    <div className="rounded-btn border border-warmBorder bg-cream px-3 py-2 dark:border-night-border dark:bg-night-soft">
      <p className="text-[10px] font-medium uppercase tracking-wide text-caption dark:text-onDark/55">{label}</p>
      <p className="mt-1 text-lg font-semibold leading-none text-charcoal dark:text-onDark">
        {busy && value === "…" ? "…" : value}
      </p>
    </div>
  );
}
