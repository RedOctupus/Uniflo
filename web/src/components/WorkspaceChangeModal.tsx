import { Link } from "react-router-dom";
import type { WorkspaceLedgerNotice } from "@/hooks/useWorkspaceLedgerFingerprintWatch";

type Props = {
  open: boolean;
  notice: WorkspaceLedgerNotice | null;
  onDismiss: () => void;
};

export function WorkspaceChangeModal({ open, notice, onDismiss }: Props) {
  if (!open || !notice) return null;

  return (
    <div
      className="fixed inset-0 z-[100] flex items-end justify-center p-4 sm:items-center"
      role="dialog"
      aria-modal="true"
      aria-labelledby="ws-change-title"
    >
      <button
        type="button"
        className="absolute inset-0 bg-black/45 backdrop-blur-[2px]"
        aria-label="关闭"
        onClick={onDismiss}
      />
      <div className="relative z-10 w-full max-w-md rounded-2xl border border-warmBorder bg-cream p-5 shadow-2xl dark:border-night-border dark:bg-night">
        <h2 id="ws-change-title" className="text-base font-semibold text-charcoal dark:text-onDark">
          任务工作区有更新
        </h2>
        <p className="mt-1 text-xs text-caption dark:text-onDark/70">
          {notice.workspaceTitle}
        </p>
        <ul className="mt-4 list-inside list-disc space-y-1.5 text-sm text-charcoal dark:text-onDark">
          {notice.lines.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
        <div className="mt-5 flex flex-wrap justify-end gap-2">
          <button
            type="button"
            className="rounded-btn border border-warmBorder px-4 py-2 text-sm text-caption transition hover:bg-surfaceSoft dark:border-night-border dark:text-onDark/80 dark:hover:bg-onDark/[0.06]"
            onClick={onDismiss}
          >
            知道了
          </button>
          <Link
            to={`/workspace?ws=${encodeURIComponent(notice.workspaceId)}`}
            className="btn-brand inline-flex items-center justify-center px-4 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/35"
            onClick={onDismiss}
          >
            进入任务工作区
          </Link>
        </div>
      </div>
    </div>
  );
}
