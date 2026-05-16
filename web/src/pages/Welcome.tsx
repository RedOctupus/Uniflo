import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { BrandLogoAnimated, BrandLogoStatic } from "@/components/BrandLogo";
import { ProtoIconPaperclip } from "@/components/PrototypeIcons";
import { useAppState } from "@/context/AppState";
import { isImeComposingKeyEvent } from "@/lib/keyboardIme";

/** 侧栏点击品牌进入的常驻欢迎首屏 */
export function Welcome() {
  const navigate = useNavigate();
  const { setPendingChatDraft } = useAppState();
  const [input, setInput] = useState("");

  const send = () => {
    const draft = input.trim();
    if (!draft) return;
    setPendingChatDraft(draft);
    setInput("");
    navigate("/chat");
  };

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

        <div className="mt-12 w-full max-w-md rounded-[18px] border border-white/46 bg-white/24 p-3 shadow-[0_18px_48px_rgba(80,62,104,0.11),inset_0_1px_0_rgba(255,255,255,0.62)] backdrop-blur-2xl dark:border-white/10 dark:bg-white/[0.05] dark:shadow-[0_18px_48px_rgba(0,0,0,0.25),inset_0_1px_0_rgba(255,255,255,0.06)]">
          <div className="mb-2 px-1 text-xs font-normal text-[#8a6f66] dark:text-onDark/65">
            我的对话输入框
          </div>
          <div className="flex items-end gap-1 rounded-[14px] border border-white/42 bg-white/28 px-2 py-2 transition focus-within:border-brand/40 focus-within:ring-2 focus-within:ring-brand/20 dark:border-white/10 dark:bg-white/[0.045] dark:focus-within:border-brand/35 dark:focus-within:ring-brand/25">
            <button
              type="button"
              className="shrink-0 cursor-default rounded-full border border-transparent bg-cream p-2.5 text-caption opacity-55 dark:bg-night dark:text-onDark/70"
              title="进入对话后可上传文件"
              aria-label="进入对话后可上传文件"
              tabIndex={-1}
            >
              <ProtoIconPaperclip className="h-5 w-5" />
            </button>
            <input
              type="text"
              className="caret-brand dark:caret-onDark min-w-0 flex-1 bg-transparent px-1 py-2 text-base font-normal text-[#14134c] outline-none placeholder:text-[#8a6f66]/70 dark:text-onDark dark:placeholder:text-onDark/55"
              style={{ caretColor: "var(--uniflo-caret)" }}
              placeholder="Message UniFlo..."
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  if (isImeComposingKeyEvent(e)) return;
                  e.preventDefault();
                  send();
                }
              }}
            />
            <button
              type="button"
              className="btn-brand shrink-0 px-5 py-2.5 text-sm disabled:cursor-not-allowed disabled:opacity-45"
              disabled={!input.trim()}
              onClick={send}
              title="发送"
            >
              发送
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
