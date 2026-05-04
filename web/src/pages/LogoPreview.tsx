import { useCallback, useEffect, useState } from "react";
import { BrandLogoAnimated, BrandLogoStatic } from "../components/BrandLogo";

export function LogoPreview() {
  const [motionPaused, setMotionPaused] = useState(false);
  const [prefersReducedMotion, setPrefersReducedMotion] = useState(false);

  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const sync = () => setPrefersReducedMotion(mq.matches);
    sync();
    mq.addEventListener("change", sync);
    return () => mq.removeEventListener("change", sync);
  }, []);

  const showMotion = !motionPaused && !prefersReducedMotion;

  const Mark = useCallback(
    ({ size, label }: { size: number; label: string }) => (
      <div className={`flex flex-col items-center ${label ? "gap-3" : ""}`}>
        {showMotion ? <BrandLogoAnimated size={size} /> : <BrandLogoStatic size={size} />}
        {label ? <span className="text-caption dark:text-onDark/60">{label}</span> : null}
      </div>
    ),
    [showMotion]
  );

  return (
    <div className="min-h-full bg-cream text-charcoal dark:bg-night dark:text-onDark">
      <div className="mx-auto flex max-w-3xl flex-col gap-14 px-6 py-12 pb-24 font-[Inter,sans-serif]">
        <header className="space-y-3 border-b border-black/10 pb-10 dark:border-goldNight-muted/30">
          <p className="text-caption uppercase tracking-[0.2em] text-caption dark:text-onDark/60">
            UniFlo
          </p>
          <h1 className="font-[Cormorant_Garamond,serif] text-3xl font-semibold tracking-tight md:text-4xl">
            恒星、轨道与流动
          </h1>
          <p className="max-w-xl text-[15px] leading-relaxed text-caption dark:text-onDark/60">
            UniFlo 是一颗恒星周围的轨道系统：中间那颗「恒星」是统一中枢（Uni）——同一套运行时、同一套上下文与编排规则；沿轨道运行的那颗「行星」是持续流过系统的工作与智能体（Flo）——任务、技能、对话与自动化一圈一圈绕着中枢跑，既不散开也不相撞。
          </p>
        </header>

        <section className="relative flex flex-col items-center gap-8 rounded-2xl bg-cream/80 px-8 py-12 shadow-sm dark:bg-night-soft dark:shadow-none dark:ring-1 dark:ring-night-border/60">
          <label className="absolute left-4 top-4 z-10 flex cursor-pointer items-center gap-2 text-xs text-caption dark:text-onDark/65">
            <input
              type="checkbox"
              className="rounded border-charcoal/30 dark:border-goldNight-muted/40"
              checked={motionPaused}
              onChange={(e) => setMotionPaused(e.target.checked)}
              aria-label="静态展示"
            />
            <span className="select-none">静态展示</span>
          </label>
          <Mark size={140} label={showMotion ? "" : "静态 · 主预览"} />
          <div className="flex items-center justify-center">
            <span className="font-[Cormorant_Garamond,serif] text-2xl font-semibold tracking-tight">
              UniFlo
            </span>
          </div>
          <p className="max-w-md text-center text-sm leading-relaxed text-caption dark:text-onDark/60">
            统一的核心，流动的协作——恒星锚定规则，行星承载负载，轨道让一切有序流转。
          </p>
        </section>

        <section className="grid gap-6 md:grid-cols-3">
          {[
            {
              title: "恒星 · 统一运行时",
              body: "中心蜜桃圆点是 Uni——同一套运行时、同一套上下文与编排规则。它是引力源，所有流转都围绕它对齐，不会散落各处。",
            },
            {
              title: "轨道 · 可编排流转",
              body: "渐变弧线是 Flo 的运行路径——任务、技能、对话与自动化沿轨道持续流动。液态呼吸感暗示系统在运转中自我调节，而非僵死的管道。",
            },
            {
              title: "行星 · Agent 与任务",
              body: "星号是实际跑在系统上的负载——Agent、工作流、每一次对话。它绕中枢公转，既不逃逸也不碰撞，流动而有秩序。",
            },
          ].map((card) => (
            <article
              key={card.title}
              className="rounded-xl border border-black/[0.06] bg-cream/60 p-5 dark:border-goldNight-muted/25 dark:bg-white/[0.04]"
            >
              <h2 className="text-sm font-semibold">{card.title}</h2>
              <p className="mt-2 text-[13px] leading-relaxed text-caption dark:text-onDark/60">{card.body}</p>
            </article>
          ))}
        </section>

        <section className="space-y-6">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-caption dark:text-onDark/60">
            静态尺寸梯度
          </h2>
          <div className="flex flex-wrap items-end justify-center gap-10 rounded-xl bg-charcoal/[0.03] px-8 py-10 dark:bg-white/[0.04]">
            {[32, 48, 64, 80].map((s) => (
              <div key={s} className="flex flex-col items-center gap-2">
                <BrandLogoStatic size={s} />
                <span className="text-caption dark:text-onDark/60">{s}px</span>
              </div>
            ))}
          </div>
        </section>

        <section className="rounded-2xl bg-[#faf9f5] px-8 py-10 dark:bg-[#242220]">
          <h2 className="mb-6 text-sm font-semibold uppercase tracking-wider text-caption dark:text-onDark/60">
            浅色画布上的对照
          </h2>
          <div className="flex flex-wrap items-center justify-center gap-16">
            <div className="flex flex-col items-center gap-2">
              <BrandLogoStatic size={48} />
              <span className="text-caption dark:text-onDark/60">仅静态</span>
            </div>
            <div className="flex flex-col items-center gap-2">
              {showMotion ? <BrandLogoAnimated size={64} /> : <BrandLogoStatic size={64} />}
              <span className="text-caption dark:text-onDark/60">
                {showMotion ? "动画（环线液态）" : "静态占位"}
              </span>
            </div>
          </div>
        </section>

        <section className="space-y-6">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-caption dark:text-onDark/60">
            首屏欢迎语
          </h2>
          <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
            {[
              {
                tag: "① 克制",
                title: "一个入口，所有工作归轨",
                sub: "文件、提问、文档——丢进来就归位，自动编排，一直在跑",
              },
              {
                tag: "② 温语",
                title: "你只管丢进来，剩下的我来",
                sub: "上传文件、直接提问、或把文档拖进来——它们会自然就位，按同一套节奏持续流动",
              },
              {
                tag: "③ 节律",
                title: "入轨 · 编排 · 运转",
                sub: "文件、提问、文档——进来就跑，不用你管",
              },
              {
                tag: "④ 意象",
                title: "你是核心，工作自然围绕",
                sub: "文件和问题进入轨道后，由统一中枢承载流转——不散开，不碰撞",
              },
              {
                tag: "⑤ 宣言",
                title: "统一核心，持续流转",
                sub: "把文件、问题或文档丢进来——它们会自动入轨，由统一运行时编排推进",
              },
            ].map((opt) => (
              <div
                key={opt.tag}
                className="flex flex-col items-center gap-4 rounded-2xl bg-[#181715] px-6 py-10 text-center"
              >
                <span className="self-start rounded-full bg-primary/15 px-3 py-0.5 text-[11px] font-medium tracking-wider text-primary">
                  {opt.tag}
                </span>
                <h3 className="font-[Cormorant_Garamond,serif] text-2xl font-normal leading-snug tracking-tight text-[#faf9f5] md:text-[28px]">
                  {opt.title}
                </h3>
                <p className="text-[13.5px] leading-relaxed text-[#a09d96]">{opt.sub}</p>
              </div>
            ))}
          </div>
        </section>

      </div>
    </div>
  );
}
