import { Link } from "react-router-dom";
import { BrandLogoAnimated, BrandLogoStatic } from "@/components/BrandLogo";
import { UniFloIconArrowRight } from "@/components/UniFloIcons";

/** 侧栏点击品牌进入的常驻欢迎首屏 */
export function Welcome() {
  return (
    <div className="mx-auto flex w-full max-w-xl flex-col items-center px-5 py-10 md:py-14">
      <div
        className={
          "flex w-full flex-col items-center rounded-[1.35rem] px-6 py-12 md:px-10 md:py-14 " +
          "bg-[rgba(252,251,247,0.92)] shadow-[0_8px_40px_rgba(20,20,19,0.06),inset_0_1px_0_rgba(255,252,245,0.65)] " +
          "dark:bg-[rgba(28,26,24,0.72)] dark:shadow-[0_12px_48px_rgba(0,0,0,0.45),inset_0_1px_0_rgba(196,186,140,0.08)] " +
          "backdrop-blur-md"
        }
      >
        <div className="mx-auto flex h-40 w-40 items-center justify-center md:h-48 md:w-48">
          <BrandLogoAnimated size={192} className="h-full w-full motion-reduce:hidden [&_svg]:block" />
          <BrandLogoStatic size={192} className="hidden h-full w-full motion-reduce:block [&_svg]:block" />
        </div>

        <h1 className="font-display mt-10 text-5xl font-normal tracking-display text-uniflo-metal md:text-6xl md:tracking-hero">
          UniFlo
        </h1>
        <p className="mt-3 text-xs font-medium uppercase tracking-[0.28em] text-caption dark:text-goldNight-muted/90">
          Intelligent flow. Natural order.
        </p>

        <div className="mt-12 flex w-full max-w-sm flex-col gap-3 sm:flex-row sm:justify-center">
          <Link
            to="/"
            className="btn-brand inline-flex items-center justify-center gap-2 rounded-btn px-8 py-3 text-sm font-medium no-underline"
          >
            进入对话
            <UniFloIconArrowRight className="h-4 w-4 opacity-90" aria-hidden />
          </Link>
          <Link
            to="/workspace"
            className={
              "inline-flex items-center justify-center rounded-btn border border-warmBorder bg-surfaceSoft px-6 py-3 text-sm font-medium text-charcoal no-underline transition " +
              "hover:border-brand/40 hover:bg-surfaceCard dark:border-night-border dark:bg-night-soft dark:text-onDark dark:hover:bg-night-highlight"
            }
          >
            工作台
          </Link>
        </div>
      </div>
    </div>
  );
}
