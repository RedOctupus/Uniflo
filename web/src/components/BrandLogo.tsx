import { CSSProperties, useId } from "react";
import { useAppState } from "@/context/AppState";

const COLORS = {
  /** 主环线：古铜高光 ↔ 苔藓暗影 */
  bronzeHi: "#dcc878",
  mossLo: "#4d583e",
  /** 核心：介于二者之间的铸造感 */
  castCore: "#857438",
} as const;

/** 可见弧长占圆周比例（与动态一致）；缺口约 18% */
export const BRAND_RING_ARC_RATIO = 0.82;

/** 深色画布：提亮古铜高光与雾苔藓 */
function logoPalette(resolvedDark: boolean) {
  if (resolvedDark) {
    return {
      ring0: "#ece4c8",
      ring1: "#a89452",
      dot: "#d4c896",
      ringStrokeBoost: 1.42 as number,
      animRing0Hi: "#f7efd8",
      animRing0Lo: "#cfc096",
      animRing1Hi: "#c4ae62",
      animRing1Lo: "#756838",
    };
  }
  return {
    ring0: COLORS.bronzeHi,
    ring1: COLORS.mossLo,
    dot: COLORS.castCore,
    ringStrokeBoost: 1.08,
    animRing0Hi: "#e8d9a0",
    animRing0Lo: "#a89050",
    animRing1Hi: "#556541",
    animRing1Lo: "#323824",
  };
}

type LogoPaletteShape = ReturnType<typeof logoPalette>;

/** 橄榄古铜品牌底（`bg-brand`）：象牙与淡黄铜锁边 */
function logoPaletteOnBrand(): LogoPaletteShape {
  return {
    ring0: "#fffefb",
    ring1: "#ebe4cc",
    dot: "#f2ebd8",
    ringStrokeBoost: 1.14,
    animRing0Hi: "#ffffff",
    animRing0Lo: "#efe6cf",
    animRing1Hi: "#dccca8",
    animRing1Lo: "#faf8f3",
  };
}

function resolveLogoPalette(resolvedDark: boolean, tone: "default" | "onBrand"): LogoPaletteShape {
  if (tone === "onBrand") return logoPaletteOnBrand();
  return logoPalette(resolvedDark);
}

interface BrandLogoProps {
  variant?: "static" | "animated";
  size?: number;
  className?: string;
  style?: CSSProperties;
  /** 浅色描边与高光，用于橄榄古铜品牌底按钮（如 FAB、聆听中语音键） */
  tone?: "default" | "onBrand";
}

const SPIKE_LIGHT_BG = "#141413";
const SPIKE_DARK_BG = "#f8f8f8";

/** 轨道「海胆」：放射刺 + 基部断裂细环，液态位移（浅色底墨刺 / 深色底近白刺） */
function SeaUrchinOrbitMark({
  spikeStroke,
  svgSize,
  mercuryUrchinFilterId,
}: {
  spikeStroke: string;
  svgSize: number;
  mercuryUrchinFilterId: string;
}) {
  const n = 16;
  const innerR = svgSize * 0.026;
  const baseOuter = svgSize * 0.086;
  const strokeW = Math.max(svgSize * 0.0085, 0.35);
  const microRingR = svgSize * 0.036;
  const dashUnit = svgSize * 0.038;

  const spikes = Array.from({ length: n }, (_, i) => {
    const θ = -Math.PI / 2 + (i / n) * Math.PI * 2;
    const jitter = 1 + (((i * 5) % 4) - 1.5) * 0.028;
    const outer = baseOuter * jitter;
    const dx = Math.cos(θ);
    const dy = Math.sin(θ);
    return (
      <line
        key={i}
        x1={dx * innerR}
        y1={dy * innerR}
        x2={dx * outer}
        y2={dy * outer}
        stroke={spikeStroke}
        strokeWidth={strokeW}
        strokeLinecap="round"
      />
    );
  });

  return (
    <g filter={`url(#${mercuryUrchinFilterId})`}>
      <circle
        cx={0}
        cy={0}
        r={microRingR}
        stroke={spikeStroke}
        strokeWidth={strokeW * 0.72}
        strokeDasharray={`${dashUnit * 0.55} ${dashUnit * 0.45}`}
        fill="none"
        opacity={0.9}
      />
      {spikes}
    </g>
  );
}

export function logoGeometry(size: number) {
  const center = size / 2;
  const ringR = size * 0.36;
  const dotR = size * 0.08;
  const strokeW = size * 0.03;
  return { center, ringR, dotR, strokeW };
}

/** 轨道路径：从 12 点顺时针闭合 */
export function circleOrbitPathFromTop(cx: number, cy: number, r: number): string {
  return [
    `M ${cx} ${cy - r}`,
    `A ${r} ${r} 0 0 1 ${cx + r} ${cy}`,
    `A ${r} ${r} 0 0 1 ${cx} ${cy + r}`,
    `A ${r} ${r} 0 0 1 ${cx - r} ${cy}`,
    `A ${r} ${r} 0 0 1 ${cx} ${cy - r}`,
  ].join(" ");
}

function ringRotateAroundCenter(center: number) {
  return `translate(${center},${center}) rotate(-90) translate(${-center},${-center})`;
}

export function BrandLogoStatic({
  size = 48,
  className,
  style,
  tone = "default",
}: Omit<BrandLogoProps, "variant">) {
  const { resolvedDark } = useAppState();
  const palette = resolveLogoPalette(resolvedDark, tone);
  const spikeStroke =
    tone === "onBrand" ? SPIKE_DARK_BG : resolvedDark ? SPIKE_DARK_BG : SPIKE_LIGHT_BG;

  const svgSize = size;
  const { center, ringR, dotR, strokeW } = logoGeometry(svgSize);
  const rid = useId().replace(/:/g, "");
  const ringGradId = `brand-ring-grad-${rid}`;
  const mercuryFilterId = `mercury-ring-s-${rid}`;
  const dotGradId = `brand-dot-grad-${rid}`;
  const mercuryDotFilterId = `mercury-dot-s-${rid}`;
  const mercuryUrchinFilterId = `mercury-urchin-s-${rid}`;

  const circumference = 2 * Math.PI * ringR;
  const sw = strokeW * palette.ringStrokeBoost;
  const dashLen = circumference * BRAND_RING_ARC_RATIO;
  const gapLen = circumference * (1 - BRAND_RING_ARC_RATIO);

  return (
    <svg
      width={svgSize}
      height={svgSize}
      viewBox={`0 0 ${svgSize} ${svgSize}`}
      fill="none"
      className={className}
      style={style}
      aria-hidden
    >
      <defs>
        <linearGradient id={ringGradId} x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor={palette.ring0}>
            <animate
              attributeName="stop-color"
              values={`${palette.ring0};${palette.ring1};${palette.ring0}`}
              dur="6s"
              repeatCount="indefinite"
            />
          </stop>
          <stop offset="55%" stopColor={palette.ring1}>
            <animate
              attributeName="stop-color"
              values={`${palette.ring1};${palette.ring0};${palette.ring1}`}
              dur="6s"
              repeatCount="indefinite"
            />
          </stop>
          <stop offset="100%" stopColor={palette.ring0}>
            <animate
              attributeName="stop-color"
              values={`${palette.ring0};${palette.ring1};${palette.ring0}`}
              dur="6s"
              repeatCount="indefinite"
            />
          </stop>
        </linearGradient>

        <filter id={mercuryFilterId} x="-80%" y="-80%" width="260%" height="260%">
          <feTurbulence type="fractalNoise" baseFrequency="0.055" numOctaves="2" seed={4} result="noise">
            <animate attributeName="baseFrequency" values="0.048;0.085;0.048" dur="6.5s" repeatCount="indefinite" />
          </feTurbulence>
          <feDisplacementMap
            in="SourceGraphic"
            in2="noise"
            scale={svgSize * 0.054}
            xChannelSelector="R"
            yChannelSelector="G"
          />
        </filter>

        <radialGradient id={dotGradId} cx="38%" cy="32%" r="78%">
          <stop offset="0%" stopColor={palette.ring0}>
            <animate
              attributeName="stop-color"
              values={`${palette.ring0};${palette.ring1};${palette.ring0}`}
              dur="5s"
              repeatCount="indefinite"
            />
          </stop>
          <stop offset="72%" stopColor={palette.dot} />
          <stop offset="100%" stopColor={palette.ring1}>
            <animate
              attributeName="stop-color"
              values={`${palette.ring1};${palette.ring0};${palette.ring1}`}
              dur="5s"
              repeatCount="indefinite"
            />
          </stop>
        </radialGradient>

        <filter id={mercuryDotFilterId} x="-120%" y="-120%" width="340%" height="340%">
          <feTurbulence type="fractalNoise" baseFrequency="0.08" numOctaves="2" seed={17} result="dotNoise">
            <animate attributeName="baseFrequency" values="0.055;0.12;0.055" dur="5.2s" repeatCount="indefinite" />
          </feTurbulence>
          <feDisplacementMap
            in="SourceGraphic"
            in2="dotNoise"
            scale={Math.max(svgSize * 0.056, dotR * 2.2)}
            xChannelSelector="R"
            yChannelSelector="G"
          />
        </filter>

        <filter id={mercuryUrchinFilterId} x="-160%" y="-160%" width="420%" height="420%">
          <feTurbulence type="fractalNoise" baseFrequency="0.11" numOctaves="2" seed={31} result="uchN">
            <animate attributeName="baseFrequency" values="0.085;0.15;0.085" dur="4.5s" repeatCount="indefinite" />
          </feTurbulence>
          <feDisplacementMap
            in="SourceGraphic"
            in2="uchN"
            scale={Math.min(Math.max(svgSize * 0.022, 0.55), svgSize * 0.045)}
            xChannelSelector="R"
            yChannelSelector="G"
          />
        </filter>
      </defs>

      <g transform={ringRotateAroundCenter(center)}>
        <circle
          cx={center}
          cy={center}
          r={ringR}
          stroke={`url(#${ringGradId})`}
          strokeWidth={sw}
          strokeLinecap="round"
          strokeDasharray={`${dashLen} ${gapLen}`}
          fill="none"
          filter={`url(#${mercuryFilterId})`}
        >
          <animate attributeName="r" values={`${ringR};${ringR * 1.02};${ringR * 0.995};${ringR}`} dur="5.5s" repeatCount="indefinite" />
          <animate
            attributeName="stroke-dashoffset"
            values={`0;${-circumference * 0.12};0`}
            dur="9s"
            repeatCount="indefinite"
          />
        </circle>
      </g>

      <circle
        cx={center}
        cy={center}
        r={dotR}
        fill={`url(#${dotGradId})`}
        filter={`url(#${mercuryDotFilterId})`}
      >
        <animate attributeName="r" values={`${dotR};${dotR * 1.06};${dotR * 0.96};${dotR}`} dur="4s" repeatCount="indefinite" />
      </circle>

      <g transform={`translate(${center}, ${center - ringR})`}>
        <SeaUrchinOrbitMark
          spikeStroke={spikeStroke}
          svgSize={svgSize}
          mercuryUrchinFilterId={mercuryUrchinFilterId}
        />
      </g>
    </svg>
  );
}

export function BrandLogoAnimated({
  size = 80,
  className,
  style,
  tone = "default",
}: Omit<BrandLogoProps, "variant">) {
  const { resolvedDark } = useAppState();
  const palette = resolveLogoPalette(resolvedDark, tone);
  const spikeStroke =
    tone === "onBrand" ? SPIKE_DARK_BG : resolvedDark ? SPIKE_DARK_BG : SPIKE_LIGHT_BG;

  const svgSize = size;
  const { center, ringR, dotR, strokeW } = logoGeometry(svgSize);
  const uid = useId().replace(/:/g, "");
  const ringGradId = `brand-ring-grad-a-${uid}`;
  const mercuryFilterId = `mercury-ring-${uid}`;
  const dotGradId = `brand-dot-grad-a-${uid}`;
  const mercuryDotFilterId = `mercury-dot-a-${uid}`;
  const mercuryUrchinFilterId = `mercury-urchin-a-${uid}`;
  const orbitPathId = `brand-orbit-${uid}`;

  const circumference = 2 * Math.PI * ringR;
  const sw = strokeW * palette.ringStrokeBoost;
  const dashLen = circumference * BRAND_RING_ARC_RATIO;
  const gapLen = circumference * (1 - BRAND_RING_ARC_RATIO);

  const orbitPathD = circleOrbitPathFromTop(center, center, ringR);

  return (
    <svg
      width={svgSize}
      height={svgSize}
      viewBox={`0 0 ${svgSize} ${svgSize}`}
      fill="none"
      className={className}
      style={style}
      aria-hidden
    >
      <defs>
        <path id={orbitPathId} d={orbitPathD} />

        <linearGradient id={ringGradId} x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor={palette.ring0}>
            <animate
              attributeName="stop-color"
              values={`${palette.animRing0Hi};${palette.animRing0Lo};${palette.animRing0Hi}`}
              dur="4s"
              repeatCount="indefinite"
            />
          </stop>
          <stop offset="100%" stopColor={palette.ring1}>
            <animate
              attributeName="stop-color"
              values={`${palette.animRing1Hi};${palette.animRing1Lo};${palette.animRing1Hi}`}
              dur="4s"
              repeatCount="indefinite"
            />
          </stop>
        </linearGradient>

        <filter id={mercuryFilterId} x="-80%" y="-80%" width="260%" height="260%">
          <feTurbulence
            type="fractalNoise"
            baseFrequency="0.055"
            numOctaves="2"
            seed={4}
            result="noise"
          >
            <animate attributeName="baseFrequency" values="0.045;0.09;0.045" dur="4.8s" repeatCount="indefinite" />
          </feTurbulence>
          <feDisplacementMap
            in="SourceGraphic"
            in2="noise"
            scale={svgSize * 0.058}
            xChannelSelector="R"
            yChannelSelector="G"
          />
        </filter>

        <radialGradient id={dotGradId} cx="38%" cy="32%" r="78%">
          <stop offset="0%" stopColor={palette.animRing0Hi}>
            <animate
              attributeName="stop-color"
              values={`${palette.animRing0Hi};${palette.animRing1Hi};${palette.animRing0Hi}`}
              dur="3.2s"
              repeatCount="indefinite"
            />
          </stop>
          <stop offset="68%" stopColor={palette.dot} />
          <stop offset="100%" stopColor={palette.animRing1Lo}>
            <animate
              attributeName="stop-color"
              values={`${palette.animRing1Lo};${palette.animRing0Lo};${palette.animRing1Lo}`}
              dur="3.2s"
              repeatCount="indefinite"
            />
          </stop>
        </radialGradient>

        <filter id={mercuryDotFilterId} x="-120%" y="-120%" width="340%" height="340%">
          <feTurbulence type="fractalNoise" baseFrequency="0.085" numOctaves="2" seed={23} result="dotNoise">
            <animate attributeName="baseFrequency" values="0.05;0.14;0.05" dur="3.9s" repeatCount="indefinite" />
          </feTurbulence>
          <feDisplacementMap
            in="SourceGraphic"
            in2="dotNoise"
            scale={Math.max(svgSize * 0.058, dotR * 2.35)}
            xChannelSelector="R"
            yChannelSelector="G"
          />
        </filter>

        <filter id={mercuryUrchinFilterId} x="-160%" y="-160%" width="420%" height="420%">
          <feTurbulence type="fractalNoise" baseFrequency="0.11" numOctaves="2" seed={41} result="uchNa">
            <animate attributeName="baseFrequency" values="0.088;0.155;0.088" dur="3.8s" repeatCount="indefinite" />
          </feTurbulence>
          <feDisplacementMap
            in="SourceGraphic"
            in2="uchNa"
            scale={Math.min(Math.max(svgSize * 0.022, 0.55), svgSize * 0.045)}
            xChannelSelector="R"
            yChannelSelector="G"
          />
        </filter>
      </defs>

      <g transform={`translate(${center} ${center})`}>
        <g>
          <animateTransform
            attributeName="transform"
            attributeType="XML"
            type="scale"
            values="1;1.06;0.98;1.04;1"
            keyTimes="0;0.25;0.5;0.75;1"
            dur="3.6s"
            repeatCount="indefinite"
          />
          <g transform={`translate(${-center} ${-center})`}>
            <g transform={ringRotateAroundCenter(center)}>
              <circle
                cx={center}
                cy={center}
                r={ringR}
                stroke={`url(#${ringGradId})`}
                strokeWidth={sw}
                strokeLinecap="round"
                strokeDasharray={`${dashLen} ${gapLen}`}
                fill="none"
                filter={`url(#${mercuryFilterId})`}
              >
                <animate
                  attributeName="stroke-dashoffset"
                  values={`0;${-circumference * 0.18};0`}
                  dur="7.5s"
                  repeatCount="indefinite"
                />
                <animate
                  attributeName="r"
                  values={`${ringR};${ringR * 1.03};${ringR * 0.97};${ringR}`}
                  dur="4.2s"
                  repeatCount="indefinite"
                />
              </circle>
            </g>

            <circle
              cx={center}
              cy={center}
              r={dotR}
              fill={`url(#${dotGradId})`}
              filter={`url(#${mercuryDotFilterId})`}
            >
              <animate
                attributeName="r"
                values={`${dotR};${dotR * 1.15};${dotR * 0.92};${dotR}`}
                dur="2.8s"
                repeatCount="indefinite"
              />
            </circle>

            <g>
              <animateMotion dur="12s" repeatCount="indefinite" rotate="0">
                <mpath href={`#${orbitPathId}`} />
              </animateMotion>
              <SeaUrchinOrbitMark
                spikeStroke={spikeStroke}
                svgSize={svgSize}
                mercuryUrchinFilterId={mercuryUrchinFilterId}
              />
            </g>
          </g>
        </g>
      </g>
    </svg>
  );
}

/** 光标用：动态轨道图标 */
export function BrandLogoCursorMark({ size = 48 }: { size?: number }) {
  return (
    <div className="pointer-events-none select-none [&_svg]:block" aria-hidden>
      <BrandLogoAnimated size={size} />
    </div>
  );
}

export function BrandLogo(props: BrandLogoProps) {
  if (props.variant === "animated") {
    return <BrandLogoAnimated {...props} />;
  }
  return <BrandLogoStatic {...props} />;
}
