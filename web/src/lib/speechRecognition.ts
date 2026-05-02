/**
 * Web Speech API helpers.
 *
 * Chromium uses the vendor-prefixed constructor and typically talks to a cloud
 * service; in some networks this fails with `network` / `service-not-allowed`
 * even when the microphone permission is granted.
 */

/** Minimal typing — lib.dom SpeechRecognition names vary across TS versions. */
export type SpeechRecognitionResultLike = {
  readonly length: number;
  readonly isFinal: boolean;
  [index: number]: { transcript: string } | undefined;
};

export type SpeechRecognitionEventLike = {
  readonly results: ArrayLike<SpeechRecognitionResultLike> & { length: number };
  /** Index of the first new/updated result in this event (continuous mode). */
  readonly resultIndex?: number;
};

/** 无识别结果（含临时片段）时，经过该时长后自动 `stop()`。 */
export const VOICE_SILENCE_MS = 5000;

export type SpeechRecognitionErrorEventLike = {
  readonly error: string;
};

export function getSpeechRecognitionConstructor(): (new () => {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  maxAlternatives: number;
  start(): void;
  stop(): void;
  abort(): void;
  onresult: ((ev: SpeechRecognitionEventLike) => void) | null;
  onerror: ((ev: SpeechRecognitionErrorEventLike) => void) | null;
  onend: (() => void) | null;
  onstart: (() => void) | null;
}) | null {
  if (typeof window === "undefined") return null;
  const w = window as typeof window & {
    SpeechRecognition?: new () => never;
    webkitSpeechRecognition?: new () => never;
  };
  const Ctor = w.SpeechRecognition ?? w.webkitSpeechRecognition;
  return Ctor ?? null;
}

/** Concatenate all segments in this event (handles interim + final). */
export function collectTranscript(ev: SpeechRecognitionEventLike): string {
  const { results } = ev;
  let text = "";
  for (let i = 0; i < results.length; i++) {
    const seg = results[i];
    const chunk = seg?.[0]?.transcript;
    if (chunk) text += chunk;
  }
  return text.trim();
}

export function speechRecognitionErrorMessage(code: string): string {
  switch (code) {
    case "not-allowed":
      return "麦克风权限被拒绝，请在浏览器地址栏「网站设置」中允许麦克风。";
    case "no-speech":
      return "未检测到语音，请看到「请开始说话」后再说，或大声一点重试。";
    case "audio-capture":
      return "无法访问麦克风，请检查是否被其他应用占用或未选择输入设备。";
    case "network":
      return "语音识别需联网；若已开权限仍失败，可能是浏览器连不上语音服务（常见于部分网络）。可换网络、关闭代理，或改用键盘输入。";
    case "service-not-allowed":
      return "当前环境不允许使用浏览器自带的语音识别服务，请改用文字输入。";
    case "aborted":
      return "语音识别已取消。";
    case "bad-grammar":
    case "language-not-supported":
      return "当前浏览器不支持该语言的语音识别。";
    default:
      return `语音识别失败（${code}）`;
  }
}
