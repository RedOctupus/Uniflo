/** Radial burst motif (four-way + diagonals), inline SVG — DESIGN.md decorative depth. */
export function BrandMark({ className = "h-[1.125rem] w-[1.125rem]" }: { className?: string }) {
  const rays = Array.from({ length: 8 }, (_, i) => {
    const a = (i * Math.PI) / 4 - Math.PI / 2;
    const x2 = 12 + Math.cos(a) * 8.5;
    const y2 = 12 + Math.sin(a) * 8.5;
    return (
      <line
        key={i}
        x1={12}
        y1={12}
        x2={x2}
        y2={y2}
        stroke="currentColor"
        strokeWidth="2.25"
        strokeLinecap="round"
      />
    );
  });
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" aria-hidden>
      {rays}
    </svg>
  );
}
