import { useId } from "react";

/** 暖粉象牙 / 深靛紫：高光→香槟→玫瑰灰→深靛紫（SVG 渐变） */
export function UniFloMetalDefs({
  ids,
}: {
  ids: { body: string; moss: string; gold: string; ink: string };
}) {
  return (
    <defs>
      <linearGradient id={ids.body} x1="14%" y1="8%" x2="88%" y2="92%">
        <stop offset="0%" stopColor="#fff8f3" />
        <stop offset="22%" stopColor="#ead5cc" />
        <stop offset="48%" stopColor="#d9c28a" />
        <stop offset="72%" stopColor="#9a8178" />
        <stop offset="100%" stopColor="#14134c" />
      </linearGradient>
      <linearGradient id={ids.moss} x1="78%" y1="12%" x2="22%" y2="88%">
        <stop offset="0%" stopColor="#8d67d9" />
        <stop offset="100%" stopColor="#24368f" />
      </linearGradient>
      <radialGradient id={ids.gold} cx="32%" cy="28%" r="72%">
        <stop offset="0%" stopColor="#fffaf7" stopOpacity={0.95} />
        <stop offset="38%" stopColor="#ead7ad" stopOpacity={0.85} />
        <stop offset="72%" stopColor="#c8a98f" stopOpacity={0.55} />
        <stop offset="100%" stopColor="#6e5b55" stopOpacity={0} />
      </radialGradient>
      <linearGradient id={ids.ink} x1="50%" y1="0%" x2="50%" y2="100%">
        <stop offset="0%" stopColor="#24368f" />
        <stop offset="100%" stopColor="#14134c" />
      </linearGradient>
    </defs>
  );
}

function useMetalIds() {
  const uid = useId().replace(/:/g, "");
  const ids = {
    body: `uf-m-${uid}-body`,
    moss: `uf-m-${uid}-moss`,
    gold: `uf-m-${uid}-gold`,
    ink: `uf-m-${uid}-ink`,
  };
  return ids;
}

const vb = "0 0 24 24";

function cxCn(className?: string) {
  return ["text-transparent", className].filter(Boolean).join(" ");
}

/** 导航 · 工作区（叠层档案） */
export function UniFloIconWorkspace({ className }: { className?: string }) {
  const ids = useMetalIds();
  return (
    <svg viewBox={vb} className={cxCn(className)} aria-hidden fill="none">
      <UniFloMetalDefs ids={ids} />
      <path
        fill={`url(#${ids.body})`}
        d="M5 8.5 11 6l8 2.5v9l-6 2.5-8-2.5v-9Z"
        opacity={0.92}
      />
      <path fill={`url(#${ids.moss})`} d="M6.5 10 11 8.75 17 10.75v7l-5 1.75L6.5 17v-7Z" opacity={0.38} />
      <path fill={`url(#${ids.body})`} d="M7 11.25 11 10l7 2v6.25l-5 1.75-7-2V11.25Z" />
      <ellipse cx="11.5" cy="9.5" rx="5" ry="1.2" fill={`url(#${ids.gold})`} opacity={0.55} />
    </svg>
  );
}

/** 导航 · 搜索（菱形透镜） */
export function UniFloIconSearch({ className }: { className?: string }) {
  const ids = useMetalIds();
  return (
    <svg viewBox={vb} className={cxCn(className)} aria-hidden>
      <UniFloMetalDefs ids={ids} />
      <path
        fill={`url(#${ids.body})`}
        d="M12 4.25 19.75 12 12 19.75 4.25 12 12 4.25Z"
      />
      <path fill={`url(#${ids.moss})`} d="M12 6.6 17.4 12 12 17.4 6.6 12 12 6.6Z" opacity={0.45} />
      <circle cx="12" cy="12" r="2.35" fill={`url(#${ids.body})`} opacity={0.85} />
      <circle cx="12" cy="12" r="2.35" fill={`url(#${ids.gold})`} opacity={0.35} />
    </svg>
  );
}

/** 导航 · 摘要（播放三角） */
export function UniFloIconSummarize({ className }: { className?: string }) {
  const ids = useMetalIds();
  return (
    <svg viewBox={vb} className={cxCn(className)} aria-hidden>
      <UniFloMetalDefs ids={ids} />
      <path fill={`url(#${ids.body})`} d="M8 6v12l11-6-11-6Z" />
      <path fill={`url(#${ids.moss})`} d="M9.35 8.35 15.65 12l-6.3 3.65V8.35Z" opacity={0.42} />
      <path fill={`url(#${ids.gold})`} d="M9 7.25 14 11 9 14.75v-7.5Z" opacity={0.45} />
    </svg>
  );
}

/** 导航 · 设置（明暗半球 · 主题意象简化） */
export function UniFloIconSettings({ className }: { className?: string }) {
  const ids = useMetalIds();
  return (
    <svg viewBox={vb} className={cxCn(className)} aria-hidden>
      <UniFloMetalDefs ids={ids} />
      <circle cx="12" cy="12" r="8.75" fill={`url(#${ids.body})`} />
      <path fill={`url(#${ids.ink})`} d="M12 3.25a8.75 8.75 0 0 0 0 17.5V3.25Z" opacity={0.88} />
      <path fill={`url(#${ids.body})`} d="M12 3.25v17.5a8.75 8.75 0 0 0 0-17.5Z" />
      <ellipse cx="15.5" cy="10" rx="3.5" ry="2.2" fill={`url(#${ids.gold})`} opacity={0.5} />
      <circle cx="12" cy="12" r="8.75" fill="none" stroke="#6e5b55" strokeOpacity={0.35} strokeWidth={0.65} />
    </svg>
  );
}

/** 通知铃铛 */
export function UniFloIconBell({ className }: { className?: string }) {
  const ids = useMetalIds();
  return (
    <svg viewBox={vb} className={cxCn(className)} aria-hidden>
      <UniFloMetalDefs ids={ids} />
      <path
        fill={`url(#${ids.body})`}
        d="M12 4.25c-2.24 0-4.06 1.68-4.06 3.75v3.92l-.82 1.85h9.76l-.82-1.85V8c0-2.07-1.82-3.75-4.06-3.75Z"
      />
      <path
        fill={`url(#${ids.moss})`}
        d="M12 5.5c-1.5 0-2.68 1.12-2.68 2.5v4.05l-.48 1.05h6.32l-.48-1.05V8c0-1.38-1.18-2.5-2.68-2.5Z"
        opacity={0.35}
      />
      <ellipse cx="12" cy="7.5" rx="3.8" ry="1.15" fill={`url(#${ids.gold})`} opacity={0.65} />
      <path fill={`url(#${ids.body})`} d="M9.55 17.85h4.9a1.55 1.4 0 0 1-2.45 1.02 1.55 1.4 0 0 1-2.45-1.02Z" opacity={0.95} />
    </svg>
  );
}

/** 主题切换 · 昼夜半球 */
export function UniFloIconTheme({ className }: { className?: string }) {
  const ids = useMetalIds();
  return (
    <svg viewBox={vb} className={cxCn(className)} aria-hidden>
      <UniFloMetalDefs ids={ids} />
      <circle cx="12" cy="12" r="9" fill={`url(#${ids.body})`} />
      <path fill={`url(#${ids.ink})`} d="M12 3a9 9 0 0 0 0 18V3Z" />
      <path fill={`url(#${ids.body})`} d="M12 3v18a9 9 0 0 0 0-18Z" />
      <circle cx="15.6" cy="9.8" r="1.65" fill={`url(#${ids.gold})`} opacity={0.55} />
      <circle cx="17.8" cy="13.8" r="0.95" fill={`url(#${ids.gold})`} opacity={0.35} />
      <circle cx="12" cy="12" r="9" fill="none" stroke="#6e5b55" strokeOpacity={0.4} strokeWidth={0.55} />
    </svg>
  );
}

/** 用户占位 · 金属边环 */
export function UniFloIconUserOrb({
  className,
  letter = "U",
}: {
  className?: string;
  letter?: string;
}) {
  const ids = useMetalIds();
  return (
    <svg viewBox={vb} className={cxCn(className)} aria-hidden>
      <UniFloMetalDefs ids={ids} />
      <circle cx="12" cy="12" r="10" fill={`url(#${ids.body})`} />
      <circle cx="12" cy="12" r="8.35" fill="#f3f1ec" className="dark:fill-night-soft" />
      <circle cx="12" cy="12" r="10" fill="none" stroke={`url(#${ids.body})`} strokeWidth={1.35} />
      <text
        x="12"
        y="13.25"
        textAnchor="middle"
        dominantBaseline="middle"
        className="fill-charcoal dark:fill-onDark text-[11px] font-semibold"
        style={{ fontFamily: "Inter, ui-sans-serif, system-ui" }}
      >
        {letter}
      </text>
      <ellipse cx="10" cy="10.5" rx="4" ry="2.5" fill={`url(#${ids.gold})`} opacity={0.22} pointerEvents="none" />
    </svg>
  );
}

/** 附件曲别针 */
export function UniFloIconPaperclip({ className }: { className?: string }) {
  const ids = useMetalIds();
  return (
    <svg viewBox={vb} className={cxCn(className)} aria-hidden fill="none">
      <UniFloMetalDefs ids={ids} />
      <path
        stroke={`url(#${ids.body})`}
        strokeWidth={2}
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M21.44 11.05 12.25 20.24a6 6 0 1 1-8.49-8.49l9.19-9.19a4 4 0 1 1 5.66 5.66l-9.2 9.19a2 2 0 1 1-2.83-2.83l8.49-8.48"
      />
    </svg>
  );
}

/** 清空对话 · 垃圾箱轮廓 */
export function UniFloIconTrash({ className }: { className?: string }) {
  const ids = useMetalIds();
  return (
    <svg viewBox={vb} className={cxCn(className)} aria-hidden fill="none">
      <UniFloMetalDefs ids={ids} />
      <path
        stroke={`url(#${ids.body})`}
        strokeWidth={1.85}
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M3 6h18M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"
      />
    </svg>
  );
}

/** 关闭 */
export function UniFloIconClose({ className }: { className?: string }) {
  const ids = useMetalIds();
  return (
    <svg viewBox={vb} className={cxCn(className)} aria-hidden fill="none">
      <UniFloMetalDefs ids={ids} />
      <path
        stroke={`url(#${ids.body})`}
        strokeWidth={2}
        strokeLinecap="round"
        d="M18 6 6 18M6 6l12 12"
      />
    </svg>
  );
}

/** 编辑铅笔 */
export function UniFloIconEdit({ className }: { className?: string }) {
  const ids = useMetalIds();
  return (
    <svg viewBox={vb} className={cxCn(className)} aria-hidden fill="none">
      <UniFloMetalDefs ids={ids} />
      <path
        fill={`url(#${ids.body})`}
        d="m15.45 5.35 3.2 3.2L9.65 17.55 6 18l.45-3.65 9-9Z"
      />
      <path
        fill="none"
        stroke={`url(#${ids.moss})`}
        strokeWidth={0.75}
        strokeLinejoin="round"
        d="m15.45 5.35 3.2 3.2-1.06 1.06-3.2-3.2 1.06-1.06Z"
        opacity={0.55}
      />
    </svg>
  );
}

/** 工作区绑定标记（小菱形） */
export function UniFloIconDiamondTiny({ className }: { className?: string }) {
  const ids = useMetalIds();
  return (
    <svg viewBox={vb} className={cxCn(className)} aria-hidden>
      <UniFloMetalDefs ids={ids} />
      <path fill={`url(#${ids.body})`} d="M12 7.25 16.25 12 12 16.75 7.75 12 12 7.25Z" />
      <path fill={`url(#${ids.gold})`} d="M12 8.85 14.35 12 12 15.15 9.65 12 12 8.85Z" opacity={0.4} />
    </svg>
  );
}

/** 右箭头（快捷卡片） */
export function UniFloIconArrowRight({ className }: { className?: string }) {
  const ids = useMetalIds();
  return (
    <svg viewBox={vb} className={cxCn(className)} aria-hidden fill="none">
      <UniFloMetalDefs ids={ids} />
      <path
        stroke={`url(#${ids.body})`}
        strokeWidth={1.85}
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M5 12h14m-5-6 6 6-6 6"
      />
    </svg>
  );
}

/** « 会话列表折叠指示 */
export function UniFloIconChevronsLeft({ className }: { className?: string }) {
  const ids = useMetalIds();
  return (
    <svg viewBox={vb} className={cxCn(className)} aria-hidden fill="none">
      <UniFloMetalDefs ids={ids} />
      <path
        stroke={`url(#${ids.body})`}
        strokeWidth={1.65}
        strokeLinecap="round"
        strokeLinejoin="round"
        d="m13 7-5 5 5 5m6-10-5 5 5 5"
      />
    </svg>
  );
}

/** » */
export function UniFloIconChevronsRight({ className }: { className?: string }) {
  const ids = useMetalIds();
  return (
    <svg viewBox={vb} className={cxCn(className)} aria-hidden fill="none">
      <UniFloMetalDefs ids={ids} />
      <path
        stroke={`url(#${ids.body})`}
        strokeWidth={1.65}
        strokeLinecap="round"
        strokeLinejoin="round"
        d="m11 7 5 5-5 5m-6-10 5 5-5 5"
      />
    </svg>
  );
}

/** ☰ 列表展开 */
export function UniFloIconMenu({ className }: { className?: string }) {
  const ids = useMetalIds();
  return (
    <svg viewBox={vb} className={cxCn(className)} aria-hidden fill="none">
      <UniFloMetalDefs ids={ids} />
      <path
        stroke={`url(#${ids.body})`}
        strokeWidth={1.75}
        strokeLinecap="round"
        d="M5 8h14M5 12h14M5 16h14"
      />
    </svg>
  );
}

/** ⌃ 收起 */
export function UniFloIconChevronUp({ className }: { className?: string }) {
  const ids = useMetalIds();
  return (
    <svg viewBox={vb} className={cxCn(className)} aria-hidden fill="none">
      <UniFloMetalDefs ids={ids} />
      <path
        stroke={`url(#${ids.body})`}
        strokeWidth={1.85}
        strokeLinecap="round"
        strokeLinejoin="round"
        d="m18 14-6-6-6 6"
      />
    </svg>
  );
}
