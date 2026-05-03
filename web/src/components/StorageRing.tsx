import { Link } from "react-router-dom";

/** 侧边栏底部存储示意，点击跳转磁盘健康页 */
export function StorageRing({ pct, collapsed }: { pct: number; collapsed?: boolean }) {
  const r = collapsed ? 13 : 36;
  const c = 2 * Math.PI * r;
  const offset = c * (1 - Math.min(100, Math.max(0, pct)) / 100);
  const size = collapsed ? "h-9 w-9" : "h-24 w-24";
  const viewBox = collapsed ? "0 0 36 36" : "0 0 88 88";
  const cx = collapsed ? 18 : 44;
  const cy = collapsed ? 18 : 44;
  const sw = collapsed ? 3 : 8;

  return (
    <Link
      to="/settings/health"
      title="查看磁盘健康"
      className={
        collapsed
          ? "mx-auto flex h-10 w-10 items-center justify-center rounded-xl border border-warmBorder bg-cream p-0 transition hover:opacity-95 dark:border-night-border dark:bg-night-soft"
          : "mx-auto flex flex-col items-center gap-2 rounded-xl border border-warmBorder bg-cream px-3 py-3 transition hover:border-charcoal/35 hover:opacity-95 dark:border-night-border dark:bg-night dark:hover:border-onDark/25"
      }
    >
      <div className={`relative ${size}`}>
        <svg viewBox={viewBox} className="h-full w-full -rotate-90">
          <circle
            cx={cx}
            cy={cy}
            r={r}
            stroke="currentColor"
            className="text-warmBorder dark:text-night-border"
            strokeWidth={sw}
            fill="none"
          />
          <circle
            cx={cx}
            cy={cy}
            r={r}
            stroke="currentColor"
            className="text-charcoal dark:text-onDark"
            strokeWidth={sw}
            fill="none"
            strokeDasharray={c}
            strokeDashoffset={offset}
            strokeLinecap="round"
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
          <span className={`font-semibold tabular-nums text-charcoal dark:text-onDark ${collapsed ? "text-[8px]" : "text-lg"}`}>
            {pct > 0 ? `${pct}%` : "—"}
          </span>
          {!collapsed && <span className="text-[10px] text-caption dark:text-onDark/65">存储</span>}
        </div>
      </div>
      {!collapsed && (
        <span className="text-center text-[11px] text-caption underline-offset-2 dark:text-onDark/65">查看磁盘健康</span>
      )}
    </Link>
  );
}
