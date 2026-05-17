import { useEffect, useRef, useState } from "react";
import type { FileBlockedEvent } from "@/lib/api";

type Props = {
  event: FileBlockedEvent | null;
  onRetry: () => void | Promise<void>;
  onCancel: () => void | Promise<void>;
};

function LockIcon({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={className} aria-hidden="true">
      <path
        fill="currentColor"
        d="M17 9.2V7a5 5 0 0 0-10 0v2.2A2.8 2.8 0 0 0 4.5 12v6.2A2.8 2.8 0 0 0 7.3 21h9.4a2.8 2.8 0 0 0 2.8-2.8V12A2.8 2.8 0 0 0 17 9.2ZM9.1 7a2.9 2.9 0 0 1 5.8 0v2.1H9.1V7Zm4 8.8v1.7h-2.2v-1.7a1.8 1.8 0 1 1 2.2 0Z"
      />
    </svg>
  );
}

function compactPath(path: string): string {
  if (path.length <= 110) return path;
  return `${path.slice(0, 46)}...${path.slice(-56)}`;
}

export function FileBlockedModal({ event, onRetry, onCancel }: Props) {
  const [submitting, setSubmitting] = useState(false);
  const cancelRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    if (!event) return;
    const t = window.setTimeout(() => cancelRef.current?.focus(), 0);
    return () => window.clearTimeout(t);
  }, [event?.event_id]);

  useEffect(() => {
    if (!event) return;
    const onKey = (keyboardEvent: KeyboardEvent) => {
      if (keyboardEvent.key === "Escape") {
        keyboardEvent.preventDefault();
        void decide(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [event]);

  if (!event) return null;

  async function decide(retry: boolean) {
    if (submitting) return;
    setSubmitting(true);
    try {
      if (retry) await onRetry();
      else await onCancel();
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-[92] flex items-end justify-center bg-[#2d210d]/42 p-4 backdrop-blur-[3px] sm:items-center"
      role="presentation"
      onMouseDown={(mouseEvent) => {
        if (mouseEvent.target === mouseEvent.currentTarget) void decide(false);
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="file-blocked-title"
        className="w-full max-w-xl overflow-hidden rounded-[28px] border border-amber-200/70 bg-[rgba(255,250,240,0.96)] text-ink shadow-[0_24px_70px_rgba(116,73,19,0.24)] backdrop-blur-2xl dark:border-amber-300/25 dark:bg-[rgba(30,24,17,0.96)] dark:text-onDark"
        onMouseDown={(mouseEvent) => mouseEvent.stopPropagation()}
      >
        <div className="flex items-start gap-4 border-b border-amber-200/70 bg-gradient-to-r from-amber-100/95 via-orange-50/95 to-white/90 px-6 py-5 dark:border-amber-300/20 dark:from-amber-950/48 dark:via-stone-900 dark:to-stone-950">
          <div className="grid h-14 w-14 shrink-0 place-items-center rounded-2xl border border-amber-300/70 bg-amber-300/20 text-amber-700 shadow-[0_0_26px_rgba(245,158,11,0.22)] dark:text-amber-200">
            <LockIcon className="h-7 w-7" />
          </div>
          <div className="min-w-0 flex-1">
            <p className="text-[11px] font-semibold uppercase tracking-[0.3em] text-amber-700/75 dark:text-amber-200/70">
              File Is Busy
            </p>
            <h2 id="file-blocked-title" className="mt-1 text-xl font-semibold tracking-tight text-ink dark:text-white">
              文件正在被其他程序占用
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-caption dark:text-onDark/70">
              Uniflo 暂时不能写入这个文件。请关闭 Word、WPS、预览窗口或其他正在使用它的程序后重试。
            </p>
          </div>
        </div>

        <div className="space-y-4 px-6 py-5">
          <div className="rounded-3xl border border-amber-200/80 bg-white/66 p-4 dark:border-amber-300/20 dark:bg-white/[0.06]">
            <p className="text-xs uppercase tracking-[0.22em] text-caption dark:text-onDark/55">被占用的文件</p>
            <code className="mt-3 block rounded-2xl border border-warmBorder/70 bg-white/78 px-3 py-2 font-mono text-xs leading-relaxed text-ink dark:border-white/10 dark:bg-black/25 dark:text-onDark">
              {compactPath(event.path)}
            </code>
          </div>

          <div className="rounded-3xl border border-amber-300/70 bg-amber-100/70 p-4 text-sm leading-relaxed text-amber-950 dark:border-amber-300/25 dark:bg-amber-500/12 dark:text-amber-100">
            这不是权限问题，而是文件当前被别的程序锁住。重试只会重新执行刚才同一个操作，不会让 Agent 生成新的命令。
          </div>

          <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
            <button
              ref={cancelRef}
              type="button"
              disabled={submitting}
              className="rounded-full border border-warmBorder bg-white/65 px-5 py-2.5 text-sm font-semibold text-caption transition hover:bg-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-amber-400/35 disabled:cursor-not-allowed disabled:opacity-50 dark:border-white/12 dark:bg-white/[0.06] dark:text-onDark/75"
              onClick={() => void decide(false)}
            >
              取消
            </button>
            <button
              type="button"
              disabled={submitting || event.retryable === false}
              className="rounded-full bg-amber-500 px-5 py-2.5 text-sm font-semibold text-white shadow-[0_16px_36px_rgba(245,158,11,0.28)] transition hover:bg-amber-400 disabled:cursor-not-allowed disabled:opacity-50"
              onClick={() => void decide(true)}
            >
              我已关闭，重试
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}
