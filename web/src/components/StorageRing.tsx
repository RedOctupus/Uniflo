import { useId } from "react";
import { Link } from "react-router-dom";
import { useAppState } from "@/context/AppState";

/** Sidebar storage indicator linking to disk health. */
export function StorageRing({ pct, collapsed }: { pct: number; collapsed?: boolean }) {
  const { resolvedDark } = useAppState();
  const uid = useId().replace(/:/g, "");
  const gradId = `storage-ring-grad-${uid}`;
  const filtId = `storage-ring-mercury-${uid}`;

  const r = collapsed ? 13 : 36;
  const c = 2 * Math.PI * r;
  const pctClamped = Math.min(100, Math.max(0, pct));
  const offset = c * (1 - pctClamped / 100);

  const size = collapsed ? "h-9 w-9" : "h-24 w-24";
  const viewBox = collapsed ? "0 0 36 36" : "0 0 88 88";
  const cx = collapsed ? 18 : 44;
  const cy = collapsed ? 18 : 44;
  const sw = collapsed ? 3 : 8;

  const mercScale = collapsed ? 2.6 : 6.2;

  const trackStroke = resolvedDark ? "rgba(234,215,173,0.18)" : "rgba(36,54,143,0.16)";

  const drift = c * 0.035;
  const animDash = `${offset};${offset - drift};${offset + drift * 0.6};${offset}`;

  return (
    <Link
      to="/settings/health"
      title="Storage Status"
      className={
        collapsed
          ? "mx-auto flex h-10 w-10 items-center justify-center rounded-xl border border-warmBorder bg-cream p-0 transition hover:opacity-95 dark:border-night-border dark:bg-night-soft"
          : "mx-auto flex flex-col items-center gap-2 rounded-xl border border-warmBorder bg-cream px-3 py-3 transition hover:border-charcoal/35 hover:opacity-95 dark:border-night-border dark:bg-night dark:hover:border-onDark/25"
      }
    >
      <div className={`relative ${size}`}>
        <svg viewBox={viewBox} className="h-full w-full -rotate-90">
          <defs>
            <linearGradient id={gradId} x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#ead7ad">
                <animate attributeName="stop-color" values="#fff8f3;#8d67d9;#ead7ad" dur="5s" repeatCount="indefinite" />
              </stop>
              <stop offset="100%" stopColor="#24368f">
                <animate attributeName="stop-color" values="#24368f;#14134c;#8d67d9" dur="5s" repeatCount="indefinite" />
              </stop>
            </linearGradient>
            <filter id={filtId} x="-65%" y="-65%" width="230%" height="230%">
              <feTurbulence type="fractalNoise" baseFrequency="0.088" numOctaves="2" seed={7} result="n" />
              <feDisplacementMap in="SourceGraphic" in2="n" scale={mercScale} xChannelSelector="R" yChannelSelector="G" />
            </filter>
          </defs>

          <circle cx={cx} cy={cy} r={r} stroke={trackStroke} strokeWidth={sw} fill="none" />

          {pctClamped > 0 ? (
            <circle
              cx={cx}
              cy={cy}
              r={r}
              stroke={`url(#${gradId})`}
              strokeWidth={sw}
              fill="none"
              strokeDasharray={c}
              strokeDashoffset={offset}
              strokeLinecap="round"
              filter={`url(#${filtId})`}
            >
              <animate attributeName="stroke-dashoffset" values={animDash} dur="7s" repeatCount="indefinite" />
              <animate
                attributeName="stroke-width"
                values={`${sw};${sw + (collapsed ? 0.45 : 1)};${sw}`}
                dur="3.4s"
                repeatCount="indefinite"
              />
            </circle>
          ) : null}
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
          <span className={`font-semibold tabular-nums text-charcoal dark:text-onDark ${collapsed ? "text-[8px]" : "text-lg"}`}>
            {pct > 0 ? `${pct}%` : "—"}
          </span>
          {!collapsed && <span className="text-[10px] text-caption dark:text-onDark/65">Storage</span>}
        </div>
      </div>
      {!collapsed && (
        <span className="text-center text-[11px] text-caption underline-offset-2 dark:text-onDark/65">Storage Status</span>
      )}
    </Link>
  );
}
