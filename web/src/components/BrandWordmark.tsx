/** 侧栏等处的「Uniflo」字标：金属渐变，随 html.dark 切换高光 */
export function BrandWordmark({ className = "" }: { className?: string }) {
  return <span className={["text-uniflo-metal", className].filter(Boolean).join(" ")}>Uniflo</span>;
}
