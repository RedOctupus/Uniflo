import { useId } from "react";
import { Link } from "react-router-dom";
import { useAppState } from "@/context/AppState";

/** 侧边栏底部存储示意，点击跳转磁盘健康页 — 进度弧为深靛紫 + 香槟粉水银流动质感 */
export function StorageRing({ pct, size = "lg" }: { pct: number; size?: "sm" | "md" | "lg" }) {
  const { resolvedDark } = useAppState();
  const uid = useId().replace(/:/g, "");
  const gradId = `storage-ring-grad-${uid}`;
  const filtId = `storage-ring-mercury-${uid}`;

  const config = {
    sm: { r: 13, viewBox: "0 0 36 36", cx: 18, cy: 18, sw: 3, mercScale: 2.6, boxSize: "h-9 w-9", fontSize: "text-[8px]" },
    md: { r: 18, viewBox: "0 0 48 48", cx: 24, cy: 24, sw: 4, mercScale: 3.5, boxSize: "h-12 w-12", fontSize: "text-[11px]" },
    lg: { r: 36, viewBox: "0 0 88 88", cx: 44, cy: 44, sw: 8, mercScale: 6.2, boxSize: "h-24 w-24", fontSize: "text-lg" },
  }[size];

  const { r, viewBox, cx, cy, sw, mercScale, boxSize } = config;
  const c = 2 * Math.PI * r;
  const pctClamped = Math.min(100, Math.max(0, pct));
  const offset = c * (1 - pctClamped / 100);

  const trackStroke = resolvedDark ? "rgba(234,215,173,0.18)" : "rgba(36,54,143,0.16)";

  const drift = c * 0.035;
  const animDash = `${offset};${offset - drift};${offset + drift * 0.6};${offset}`;

  return (
    <Link
      to="/settings/health"
      title="存储状态"
      className="shrink-0 flex items-center justify-center rounded-xl border border-warmBorder bg-cream p-0 transition hover:opacity-95 dark:border-night-border dark:bg-night-soft"
    >
      <div className={`relative ${boxSize}`}>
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
                values={`${sw};${sw + (size === "sm" ? 0.45 : size === "md" ? 0.6 : 1)};${sw}`}
                dur="3.4s"
                repeatCount="indefinite"
              />
            </circle>
          ) : null}
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
          <span className={`font-semibold tabular-nums text-charcoal dark:text-onDark ${size === "sm" ? "text-[8px]" : size === "md" ? "text-[11px]" : "text-lg"}`}>
            {pct > 0 ? `${pct}%` : "—"}
          </span>
        </div>
      </div>
    </Link>
  );
}
