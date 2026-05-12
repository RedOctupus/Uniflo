import type { KeyboardEvent as ReactKeyboardEvent } from "react";

/** 中文等 IME 正在组字：此时 Enter 应只上屏，不应触发发送 / 提交 */
export function isImeComposingKeyEvent(e: ReactKeyboardEvent): boolean {
  if (e.nativeEvent.isComposing) return true;
  /** 部分浏览器在组字过程中 keyCode 为 229 */
  return e.keyCode === 229;
}
