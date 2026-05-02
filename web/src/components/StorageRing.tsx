import { Link } from "react-router-dom";

/** 手册：侧边栏底部环形存储指示器，点击跳转 Drive Health */
export function StorageRing({ pct }: { pct: number }) {
  const r = 36;
  const c = 2 * Math.PI * r;
  const offset = c * (1 - Math.min(100, Math.max(0, pct)) / 100);

  return (
    <Link
      to="/health"
      className="mt-auto flex flex-col items-center gap-2 rounded-2xl border border-surface-border bg-surface-card/80 px-3 py-3 transition hover:border-brand hover:shadow-card"
    >
      <div className="relative h-24 w-24">
        <svg viewBox="0 0 88 88" className="h-full w-full -rotate-90">
          <circle
            cx="44"
            cy="44"
            r={r}
            stroke="currentColor"
            className="text-surface-border"
            strokeWidth="8"
            fill="none"
          />
          <circle
            cx="44"
            cy="44"
            r={r}
            stroke="currentColor"
            className="text-brand"
            strokeWidth="8"
            fill="none"
            strokeDasharray={c}
            strokeDashoffset={offset}
            strokeLinecap="round"
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
          <span className="text-lg font-bold text-ink">{pct}%</span>
          <span className="text-[10px] text-ink-muted">Storage</span>
        </div>
      </div>
      <span className="text-center text-[11px] text-ink-muted">Tap for Drive Health</span>
    </Link>
  );
}
