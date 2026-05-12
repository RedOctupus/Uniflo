import { useCallback, useRef, useState, type MutableRefObject } from "react";
import {
  getSpeechRecognitionConstructor,
  speechRecognitionErrorMessage,
  VOICE_SILENCE_MS,
} from "@/lib/speechRecognition";

export type VoiceRecognitionCompletePayload = {
  /** Full composer text after recognition stopped (`prefix` + transcript). */
  combinedText: string;
  hadTranscript: boolean;
};

export function useVoiceInput(options: {
  onTranscript: (text: string) => void;
  /** Read once when recognition starts; prepended to live transcript so existing input is not replaced. */
  prefixSourceRef?: MutableRefObject<string>;
  enabled?: boolean;
  toast: (msg: string, t?: "ok" | "err" | "info") => void;
  /** Fires once when the recognition session ends (including silence stop). */
  onRecognitionComplete?: (payload: VoiceRecognitionCompletePayload) => void;
}) {
  const { onTranscript, prefixSourceRef, enabled = true, toast, onRecognitionComplete } = options;
  const [listening, setListening] = useState(false);
  const listeningRef = useRef(false);

  const startListening = useCallback(() => {
    if (!enabled) {
      toast("语音输入已关闭", "info");
      return;
    }
    const SR = getSpeechRecognitionConstructor();
    if (!SR) {
      toast("当前浏览器不支持语音识别（请使用 Chrome / Edge 桌面版）", "err");
      return;
    }
    if (listeningRef.current) {
      toast("正在聆听中，请说完或稍候再试", "info");
      return;
    }
    const prefix = prefixSourceRef?.current ?? "";
    const rec = new SR();
    rec.lang = "zh-CN";
    rec.interimResults = true;
    rec.continuous = true;
    rec.maxAlternatives = 1;

    let finalBuffer = "";
    let lastDisplay = "";
    let endedWithError = false;

    let silenceTimer: ReturnType<typeof setTimeout> | null = null;
    const clearSilenceTimer = () => {
      if (silenceTimer !== null) { clearTimeout(silenceTimer); silenceTimer = null; }
    };
    const scheduleSilenceStop = () => {
      clearSilenceTimer();
      silenceTimer = setTimeout(() => {
        silenceTimer = null;
        try { rec.stop(); } catch { /* noop */ }
      }, VOICE_SILENCE_MS);
    };

    rec.onstart = () => { scheduleSilenceStop(); };

    rec.onresult = (ev) => {
      const start = typeof ev.resultIndex === "number" ? ev.resultIndex : 0;
      let interim = "";
      for (let i = start; i < ev.results.length; i++) {
        const seg = ev.results[i];
        if (!seg?.[0]) continue;
        const piece = seg[0].transcript;
        if (seg.isFinal) finalBuffer += piece;
        else interim += piece;
      }
      lastDisplay = (finalBuffer + interim).trim();
      onTranscript(prefix + lastDisplay);
      scheduleSilenceStop();
    };

    rec.onerror = (ev) => {
      clearSilenceTimer();
      const code = ev.error || "unknown";
      if (code === "aborted") return;
      endedWithError = true;
      toast(speechRecognitionErrorMessage(code), code === "no-speech" ? "info" : "err");
    };

    rec.onend = () => {
      clearSilenceTimer();
      listeningRef.current = false;
      setListening(false);
      const combinedText = `${prefix}${lastDisplay}`;
      onRecognitionComplete?.({ combinedText, hadTranscript: lastDisplay.trim().length > 0 });
      if (!endedWithError && lastDisplay.trim()) toast("语音识别完成", "ok");
    };

    try {
      listeningRef.current = true;
      setListening(true);
      rec.start();
      toast(`请开始说话…（${VOICE_SILENCE_MS / 1000} 秒无声音将自动结束）`, "info");
    } catch {
      listeningRef.current = false;
      setListening(false);
      clearSilenceTimer();
      toast("无法启动语音识别，请稍后重试。", "err");
    }
  }, [enabled, onTranscript, onRecognitionComplete, prefixSourceRef, toast]);

  return { listening, startListening };
}
