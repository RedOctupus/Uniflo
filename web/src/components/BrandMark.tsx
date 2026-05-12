import { BrandLogoStatic } from "./BrandLogo";

/** 侧栏 / 底栏等品牌位：内置较高 raster 便于放大仍清晰 */
export function BrandMark({ className = "h-[1.125rem] w-[1.125rem]" }: { className?: string }) {
  return <BrandLogoStatic size={72} className={className} />;
}
