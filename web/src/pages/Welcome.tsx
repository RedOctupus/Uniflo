import { Link } from "react-router-dom";
import { BrandLogoAnimated, BrandLogoStatic } from "@/components/BrandLogo";
import { ProtoIconArrowRight } from "@/components/PrototypeIcons";

/** 侧栏点击品牌进入的常驻欢迎首屏 */
export function Welcome() {
  return (
    <div className="mx-auto flex w-full max-w-2xl flex-col items-center px-5 py-10 md:py-14">
      <div
        className={
          "flex w-full flex-col items-center rounded-[28px] border border-white/60 px-6 py-12 md:px-12 md:py-14 " +
          "bg-[linear-gradient(145deg,rgba(255,249,238,0.88),rgba(250,235,226,0.76)_52%,rgba(241,236,224,0.82))] " +
          "shadow-[0_28px_90px_rgba(112,83,72,0.14),inset_0_1px_0_rgba(255,255,255,0.76)] backdrop-blur-2xl " +
          "dark:border-white/10 dark:bg-[linear-gradient(145deg,rgba(32,27,31,0.82),rgba(24,20,28,0.78)_55%,rgba(42,35,44,0.72))] " +
          "dark:shadow-[0_28px_90px_rgba(0,0,0,0.42),inset_0_1px_0_rgba(255,255,255,0.08)]"
        }
      >
        <div className="mx-auto flex h-40 w-40 items-center justify-center rounded-full bg-[radial-gradient(circle_at_35%_28%,rgba(253,245,242,0.92),rgba(249,236,230,0.38)_48%,transparent_72%)] drop-shadow-[0_18px_30px_rgba(107,102,79,0.14)] md:h-48 md:w-48">
          <BrandLogoAnimated size={188} className="h-full w-full motion-reduce:hidden [&_svg]:block" />
          <BrandLogoStatic size={188} className="hidden h-full w-full motion-reduce:block [&_svg]:block" />
        </div>

        <h1 className="font-display mt-10 text-5xl font-normal tracking-display text-[#6b564f] drop-shadow-[0_8px_14px_rgba(107,86,79,0.16)] md:text-6xl md:tracking-hero dark:text-[#f2e8dc]">
          UniFlo
        </h1>
        <p className="mt-3 text-xs font-medium uppercase tracking-[0.28em] text-[#8a6f66] dark:text-[#ead7ad]/90">
          Intelligent flow. Natural order.
        </p>

        <div className="mt-12 flex w-full max-w-sm flex-col gap-3 sm:flex-row sm:justify-center">
          <Link
            to="/chat"
            className="typeless-primary inline-flex items-center justify-center gap-2 px-8 py-3 text-sm font-medium no-underline transition hover:brightness-105 active:translate-y-px"
          >
            进入对话
            <ProtoIconArrowRight className="h-4 w-4 text-current opacity-90" aria-hidden />
          </Link>
          <Link
            to="/workspace"
            className={
              "inline-flex items-center justify-center rounded-[13px] border border-[#d9dee8]/80 bg-[rgba(255,250,246,0.42)] px-6 py-3 text-sm font-medium text-[#14134c] no-underline shadow-[inset_0_1px_0_rgba(255,255,255,0.72)] transition " +
              "hover:border-[#b8bfce] hover:bg-[rgba(255,250,246,0.58)] active:translate-y-px dark:border-white/10 dark:bg-white/[0.07] dark:text-onDark dark:hover:bg-white/[0.10]"
            }
          >
            工作台
          </Link>
        </div>
      </div>
    </div>
  );
}
