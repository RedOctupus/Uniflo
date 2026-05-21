import { useId } from "react";

type UnifloMascotProps = {
  className?: string;
  /** Hero uses slow float; inline avatars should disable motion. */
  animate?: boolean;
};

/** Lightweight SVG mascot for the AI home hero (no external assets). */
export function UnifloMascot({ className, animate = true }: UnifloMascotProps) {
  const uid = useId().replace(/:/g, "");
  const bodyId = `uf-body-${uid}`;
  const scarfId = `uf-scarf-${uid}`;

  return (
    <div className={`${animate ? "motion-safe:animate-float" : ""} ${className ?? ""}`} aria-hidden>
      <svg
        className="h-full w-full drop-shadow-xl"
        viewBox="0 0 128 148"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <defs>
          <linearGradient id={bodyId} x1="22" y1="12" x2="108" y2="132" gradientUnits="userSpaceOnUse">
            <stop stopColor="#fff8f3" />
            <stop offset="0.48" stopColor="#ead5cc" />
            <stop offset="1" stopColor="#8d67d9" />
          </linearGradient>
          <linearGradient id={scarfId} x1="40" y1="72" x2="92" y2="92" gradientUnits="userSpaceOnUse">
            <stop stopColor="#24368f" />
            <stop offset="1" stopColor="#8d67d9" />
          </linearGradient>
        </defs>
        <ellipse cx="64" cy="118" rx="38" ry="11" fill={`url(#${bodyId})`} opacity="0.22" />
        <path d="M88 96 Q108 104 114 126 Q96 118 88 96Z" fill={`url(#${bodyId})`} opacity="0.92" />
        <path
          d="M64 26 C36 26 20 52 20 78 C20 104 40 124 64 124 C88 124 108 104 108 78 C108 52 92 26 64 26Z"
          fill={`url(#${bodyId})`}
        />
        <path d="M40 74 Q64 90 88 74 L90 82 Q64 98 38 82 Z" fill={`url(#${scarfId})`} opacity="0.96" />
        <ellipse cx="50" cy="68" rx="7.5" ry="10" fill="#14134c" />
        <ellipse cx="78" cy="68" rx="7.5" ry="10" fill="#14134c" />
        <ellipse cx="52.5" cy="65" rx="2.8" ry="3.2" fill="#ffffff" opacity="0.75" />
        <ellipse cx="80.5" cy="65" rx="2.8" ry="3.2" fill="#ffffff" opacity="0.75" />
        <path d="M54 92 Q64 99 74 92" stroke="#14134c" strokeWidth="2.5" strokeLinecap="round" />
      </svg>
    </div>
  );
}
