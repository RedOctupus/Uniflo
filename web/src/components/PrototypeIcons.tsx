type IconProps = { className?: string };

function cx(className?: string) {
  return ["text-[#20337f] dark:text-onDark", className].filter(Boolean).join(" ");
}

function Svg({ className, children }: IconProps & { children: React.ReactNode }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      className={cx(className)}
      aria-hidden
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {children}
    </svg>
  );
}

export function ProtoIconHome({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="m4.5 11 7.5-6 7.5 6" />
      <path d="M6.8 10.2v8.1h10.4v-8.1" />
      <path d="M10 18.3v-4.4h4v4.4" />
    </Svg>
  );
}

export function ProtoIconChat({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="M5.2 6.2h13.6a2 2 0 0 1 2 2v6.7a2 2 0 0 1-2 2H10l-4.8 3v-3.1a2 2 0 0 1-2-2V8.2a2 2 0 0 1 2-2Z" />
      <path d="M8 10.2h8" />
      <path d="M8 13.4h5.4" />
    </Svg>
  );
}

export function ProtoIconFlow({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="M12 4.2v3.1" />
      <path d="M12 16.7v3.1" />
      <path d="M5.8 8.4A7.2 7.2 0 0 0 4.6 12a7.4 7.4 0 0 0 7.4 7.4" />
      <path d="M18.2 15.6A7.2 7.2 0 0 0 19.4 12 7.4 7.4 0 0 0 12 4.6" />
      <path d="m16.8 15.9 1.8-.4.4 1.9" />
      <path d="m7.2 8.1-1.8.4L5 6.6" />
    </Svg>
  );
}

export function ProtoIconMemory({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="M7 5.5h10v14l-5-3-5 3v-14Z" />
      <path d="M9.8 8.7h4.4" />
    </Svg>
  );
}

export function ProtoIconInsights({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="M5.5 19V11" />
      <path d="M10 19V7.5" />
      <path d="M14.5 19V9.5" />
      <path d="M19 19V5" />
      <path d="M4 19h16" />
    </Svg>
  );
}

export function ProtoIconSettings({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="M12 8.6a3.4 3.4 0 1 0 0 6.8 3.4 3.4 0 0 0 0-6.8Z" />
      <path d="M18.6 10.2 20 12l-1.4 1.8.2 2.3-2.2.8-1.3 1.9-2.3-.6-2.3.6-1.3-1.9-2.2-.8.2-2.3L4 12l1.4-1.8-.2-2.3 2.2-.8 1.3-1.9 2.3.6 2.3-.6 1.3 1.9 2.2.8-.2 2.3Z" />
    </Svg>
  );
}

export function ProtoIconSearch({ className }: IconProps) {
  return (
    <Svg className={className}>
      <circle cx="10.8" cy="10.8" r="5.6" />
      <path d="m15 15 4.2 4.2" />
    </Svg>
  );
}

export function ProtoIconBell({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="M7.4 10.2a4.6 4.6 0 1 1 9.2 0v3.5l1.4 2.1H6l1.4-2.1v-3.5Z" />
      <path d="M10.2 18.1a2 2 0 0 0 3.6 0" />
    </Svg>
  );
}

export function ProtoIconSun({ className }: IconProps) {
  return (
    <Svg className={className}>
      <circle cx="12" cy="12" r="3.4" />
      <path d="M12 3.6v2" />
      <path d="M12 18.4v2" />
      <path d="m5.8 5.8 1.4 1.4" />
      <path d="m16.8 16.8 1.4 1.4" />
      <path d="M3.6 12h2" />
      <path d="M18.4 12h2" />
      <path d="m5.8 18.2 1.4-1.4" />
      <path d="m16.8 7.2 1.4-1.4" />
    </Svg>
  );
}

export function ProtoIconClock({ className }: IconProps) {
  return (
    <Svg className={className}>
      <circle cx="12" cy="12" r="7.5" />
      <path d="M12 7.8v4.5l3 1.7" />
    </Svg>
  );
}

export function ProtoIconFocus({ className }: IconProps) {
  return (
    <Svg className={className}>
      <circle cx="12" cy="12" r="6.8" />
      <circle cx="12" cy="12" r="2.4" />
      <path d="M17 7 20 4" />
      <path d="M18.4 4H20v1.6" />
    </Svg>
  );
}

export function ProtoIconStar({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="m12 4.4 2.1 4.4 4.8.7-3.5 3.4.8 4.8-4.2-2.3-4.2 2.3.8-4.8-3.5-3.4 4.8-.7L12 4.4Z" />
    </Svg>
  );
}

export function ProtoIconCalendar({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="M6.2 6.4h11.6a1.8 1.8 0 0 1 1.8 1.8v9.2a1.8 1.8 0 0 1-1.8 1.8H6.2a1.8 1.8 0 0 1-1.8-1.8V8.2a1.8 1.8 0 0 1 1.8-1.8Z" />
      <path d="M8 4.2v4" />
      <path d="M16 4.2v4" />
      <path d="M4.4 10h15.2" />
    </Svg>
  );
}

export function ProtoIconArrowRight({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="M5 12h14" />
      <path d="m14 7 5 5-5 5" />
    </Svg>
  );
}

export function ProtoIconSliders({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="M5 7h14" />
      <path d="M5 12h14" />
      <path d="M5 17h14" />
      <circle cx="9" cy="7" r="1.5" fill="currentColor" stroke="none" />
      <circle cx="15" cy="12" r="1.5" fill="currentColor" stroke="none" />
      <circle cx="11" cy="17" r="1.5" fill="currentColor" stroke="none" />
    </Svg>
  );
}

export function ProtoIconPaperclip({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="m19 11-7.8 7.8a4.3 4.3 0 0 1-6.1-6.1l8.2-8.2a3 3 0 0 1 4.2 4.2l-8.1 8.1a1.7 1.7 0 0 1-2.4-2.4l7.2-7.2" />
    </Svg>
  );
}
