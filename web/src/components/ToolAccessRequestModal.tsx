import { useEffect, useRef, useState } from "react";
import type { ToolAccessRequest } from "@/lib/api";

type Props = {
  request: ToolAccessRequest | null;
  onApprove: () => void | Promise<void>;
  onReject: () => void | Promise<void>;
};

function WarningIcon({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={className} aria-hidden="true">
      <path
        fill="currentColor"
        d="M12 2.6 1.9 20.1a1.4 1.4 0 0 0 1.2 2.1h17.8a1.4 1.4 0 0 0 1.2-2.1L12 2.6Zm1.1 15.6h-2.2v-2.1h2.2v2.1Zm0-4h-2.2V8h2.2v6.2Z"
      />
    </svg>
  );
}

function TerminalIcon({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={className} aria-hidden="true">
      <path
        fill="currentColor"
        d="M3.8 5.1h16.4c1 0 1.8.8 1.8 1.8v10.2c0 1-.8 1.8-1.8 1.8H3.8c-1 0-1.8-.8-1.8-1.8V6.9c0-1 .8-1.8 1.8-1.8Zm1.4 3.8 3 3-3 3 1.4 1.4 4.4-4.4-4.4-4.4-1.4 1.4Zm7.1 6.3h6.2v-2h-6.2v2Z"
      />
    </svg>
  );
}

function pathLabel(path: string): string {
  if (path.length <= 86) return path;
  return `${path.slice(0, 34)}...${path.slice(-46)}`;
}

export function ToolAccessRequestModal({ request, onApprove, onReject }: Props) {
  const [confirmed, setConfirmed] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const rejectRef = useRef<HTMLButtonElement | null>(null);
  const isCommandExecution = request?.tool_name === "exec" || request?.operation === "exec";
  const isHigh = isCommandExecution || request?.risk_level === "high";
  const command = String(request?.context?.command ?? "");
  const workingDir = String(request?.context?.working_dir ?? "");

  useEffect(() => {
    if (!request) return;
    setConfirmed(false);
    const t = window.setTimeout(() => rejectRef.current?.focus(), 0);
    return () => window.clearTimeout(t);
  }, [request?.request_id]);

  useEffect(() => {
    if (!request) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        void onReject();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [request, onReject]);

  if (!request) return null;

  const approveDisabled = submitting || (isCommandExecution && !confirmed);

  async function decide(approved: boolean) {
    if (submitting) return;
    setSubmitting(true);
    try {
      if (approved) await onApprove();
      else await onReject();
    } finally {
      setSubmitting(false);
    }
  }

  if (isCommandExecution) {
    return (
      <div
        className="fixed inset-0 z-[90] flex items-end justify-center bg-[#180707]/70 p-4 backdrop-blur-[3px] sm:items-center"
        role="presentation"
        onMouseDown={(event) => {
          if (event.target === event.currentTarget) void decide(false);
        }}
      >
        <section
          role="dialog"
          aria-modal="true"
          aria-labelledby="tool-access-command-title"
          className="w-full max-w-2xl overflow-hidden rounded-[28px] border border-red-300/70 bg-[#190b0d]/96 text-red-50 shadow-[0_30px_90px_rgba(105,13,24,0.48)]"
          onMouseDown={(event) => event.stopPropagation()}
        >
          <div className="flex items-start gap-4 border-b border-red-300/25 bg-gradient-to-r from-red-950 via-[#2b0c12] to-[#10070a] px-6 py-5">
            <div className="grid h-14 w-14 shrink-0 place-items-center rounded-2xl border border-red-300/45 bg-red-500/15 text-red-200 shadow-[0_0_28px_rgba(248,113,113,0.28)]">
              <WarningIcon className="h-8 w-8" />
            </div>
            <div className="min-w-0 flex-1">
              <p className="text-[11px] font-semibold uppercase tracking-[0.32em] text-red-200/75">High Risk Authorization</p>
              <h2 id="tool-access-command-title" className="mt-1 text-2xl font-semibold tracking-tight text-white">
                本地命令执行授权
              </h2>
              <p className="mt-2 text-sm leading-relaxed text-red-100/75">
                这条命令可能让 Agent 直接操作你电脑上的本地文件，或启动外部程序。请只在你看懂命令和执行目录时授权，本次授权只执行一次。
              </p>
            </div>
            <TerminalIcon className="mt-1 h-8 w-8 shrink-0 text-red-200/65" />
          </div>

          <div className="space-y-4 px-6 py-5">
            <div className="rounded-2xl border border-red-300/25 bg-black/48 p-4">
              <p className="text-xs uppercase tracking-[0.22em] text-red-200/60">将要执行的命令</p>
              <pre className="mt-2 max-h-44 overflow-auto whitespace-pre-wrap break-words font-mono text-sm leading-relaxed text-red-50">
                {command || "(empty command)"}
              </pre>
              <p className="mt-4 text-xs uppercase tracking-[0.22em] text-red-200/60">执行目录</p>
              <code className="mt-2 block rounded-xl bg-red-950/45 px-3 py-2 font-mono text-xs text-red-50">
                {workingDir || request.paths[0]}
              </code>
            </div>

            <div className="rounded-2xl border border-red-300/25 bg-red-500/10 p-4 text-sm leading-relaxed text-red-50/90">
              <p className="font-semibold text-red-100">为什么需要谨慎</p>
              <ul className="mt-2 space-y-1.5">
                <li>它可能读取、修改、移动或删除你电脑上的本地文件。</li>
                <li>它可能调用系统程序或外部工具，影响范围比普通文件整理更大。</li>
                <li>授权只对这条命令和这个目录生效一次。</li>
              </ul>
            </div>

            <label className="flex cursor-pointer items-start gap-3 rounded-2xl border border-red-300/20 bg-black/25 p-4 text-sm text-red-50/88">
              <input
                type="checkbox"
                className="mt-1 h-4 w-4 accent-red-500"
                checked={confirmed}
                onChange={(event) => setConfirmed(event.target.checked)}
              />
              <span>我已确认命令内容和执行目录，并理解它可能直接操作我的本地文件。</span>
            </label>

            <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
              <button
                ref={rejectRef}
                type="button"
                className="rounded-full border border-red-200/45 bg-white/10 px-5 py-2.5 text-sm font-semibold text-red-50 transition hover:bg-white/18 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-200/60"
                onClick={() => void decide(false)}
              >
                不允许执行
              </button>
              <button
                type="button"
                disabled={approveDisabled}
                className="rounded-full border border-red-400 bg-red-500 px-5 py-2.5 text-sm font-semibold text-white shadow-[0_14px_32px_rgba(239,68,68,0.35)] transition hover:bg-red-400 disabled:cursor-not-allowed disabled:opacity-45"
                onClick={() => void decide(true)}
              >
                我理解风险，只执行这一次
              </button>
            </div>
          </div>
        </section>
      </div>
    );
  }

  return (
    <div
      className="fixed inset-0 z-[90] flex items-end justify-center bg-[#231b2d]/38 p-4 backdrop-blur-sm sm:items-center"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) void decide(false);
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="tool-access-title"
        className="w-full max-w-xl overflow-hidden rounded-[28px] border border-white/55 bg-[rgba(255,250,246,0.94)] text-ink shadow-[0_24px_70px_rgba(68,54,43,0.22)] backdrop-blur-2xl dark:border-white/12 dark:bg-[rgba(28,25,23,0.94)] dark:text-onDark"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <div className="border-b border-warmBorder/70 px-6 py-5 dark:border-night-border">
          <p className="text-[11px] font-semibold uppercase tracking-[0.32em] text-caption dark:text-onDark/55">Local File Authorization</p>
          <h2 id="tool-access-title" className="mt-1 text-xl font-semibold tracking-tight">
            允许 Agent 操作本地文件？
          </h2>
          <p className="mt-2 text-sm leading-relaxed text-caption dark:text-onDark/68">
            本次授权只对弹窗内路径和操作生效。整理类操作会在执行前创建可回滚快照。
          </p>
        </div>

        <div className="space-y-4 px-6 py-5">
          <div className="grid gap-3 rounded-3xl border border-warmBorder/70 bg-white/58 p-4 dark:border-night-border dark:bg-white/[0.06]">
            <div className="flex items-center justify-between gap-3">
              <span className="text-xs uppercase tracking-[0.22em] text-caption dark:text-onDark/55">操作</span>
              <span className={`rounded-full px-3 py-1 text-xs font-semibold ${isHigh ? "bg-amber-200/80 text-amber-950" : "bg-brand/12 text-brand"}`}>
                {request.tool_name} / {request.operation}
              </span>
            </div>
            <p className="text-sm leading-relaxed text-caption dark:text-onDark/70">{request.reason}</p>
          </div>

          <div className="rounded-3xl border border-warmBorder/70 bg-white/64 p-4 dark:border-night-border dark:bg-white/[0.06]">
            <p className="text-xs uppercase tracking-[0.22em] text-caption dark:text-onDark/55">路径</p>
            <div className="mt-3 space-y-2">
              {request.paths.map((path) => (
                <code
                  key={path}
                  className="block rounded-2xl border border-warmBorder/70 bg-white/70 px-3 py-2 font-mono text-xs text-ink dark:border-white/10 dark:bg-black/25 dark:text-onDark"
                >
                  {pathLabel(path)}
                </code>
              ))}
            </div>
          </div>

          {isHigh ? (
            <div className="rounded-3xl border border-amber-300/80 bg-amber-100/70 p-4 text-sm text-amber-950 dark:border-amber-300/30 dark:bg-amber-500/12 dark:text-amber-100">
              该操作风险较高，可能删除或替换文件。确认前请核对路径。
            </div>
          ) : null}

          <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
            <button
              ref={rejectRef}
              type="button"
              className="rounded-full border border-warmBorder bg-white/65 px-5 py-2.5 text-sm font-semibold text-caption transition hover:bg-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/25 dark:border-white/12 dark:bg-white/[0.06] dark:text-onDark/75"
              onClick={() => void decide(false)}
            >
              不允许
            </button>
            <button
              type="button"
              disabled={submitting}
              className="rounded-full bg-brand px-5 py-2.5 text-sm font-semibold text-white shadow-[0_16px_36px_rgba(43,60,178,0.26)] transition hover:opacity-95 disabled:cursor-not-allowed disabled:opacity-50"
              onClick={() => void decide(true)}
            >
              允许本次操作
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}
