import { useCallback, useEffect, useRef } from "react";
import { BrandLogoCursorMark } from "./BrandLogo";

type CursorState = "default" | "hover" | "text";

const MARK_SIZE = 48;
const TRAIL_COUNT = 10;
/** 锚点轨迹采样长度（帧）；拖尾从这些点往后取 */
const TRAIL_HISTORY_MAX = 64;
/** 跳过最近若干帧；过小会与图标中心蜜桃圆叠成「第二颗点」 */
const TRAIL_HISTORY_SKIP = 10;
/** 相邻拖尾粒子在历史中的帧间距（越大尾部越长、粒子间距越大） */
const TRAIL_STRIDE = 3;
/** 粒子距指针锚点小于此像素则淡出，避免与中心实心圆视觉上分离成两颗 */
const TRAIL_CORE_GUARD_PX = 14;
const TRAIL_CORE_SOFT_PX = 12;
/** 指针跳跃超过此距离（px）则重置拖尾历史，防止拉丝 */
const POINTER_JUMP_PX = 380;

export function CustomCursor() {
  const stateRef = useRef<CursorState>("default");
  const visibleRef = useRef(true);
  const containerRef = useRef<HTMLDivElement>(null);
  const markRef = useRef<HTMLDivElement>(null);
  const markInnerRef = useRef<HTMLDivElement>(null);
  const textCaretRef = useRef<HTMLDivElement>(null);
  const trailRefs = useRef<(HTMLDivElement | null)[]>([]);

  const mouse = useRef({ x: -100, y: -100 });
  const anchorHist = useRef<{ x: number; y: number }[]>([]);
  /** 已与指针对齐过（避免从 (-100,-100) 缓入屏幕造成「左上角幽灵拖尾」） */
  const anchorSyncedRef = useRef(false);

  const rafId = useRef(0);

  useEffect(() => {
    const root = document.documentElement;
    root.classList.add("uniflo-custom-cursor-enabled");
    return () => {
      root.classList.remove("uniflo-custom-cursor-enabled");
    };
  }, []);

  useEffect(() => {
    const loop = () => {
      const mx = mouse.current.x;
      const my = mouse.current.y;
      const mark = markRef.current;
      const caret = textCaretRef.current;

      if (!mark || !caret) {
        rafId.current = requestAnimationFrame(loop);
        return;
      }

      if (!visibleRef.current) {
        mark.style.opacity = "0";
        caret.style.opacity = "0";
        for (let i = 0; i < TRAIL_COUNT; i++) {
          const node = trailRefs.current[i];
          if (node) node.style.opacity = "0";
        }
        anchorSyncedRef.current = false;
        rafId.current = requestAnimationFrame(loop);
        return;
      }

      if (stateRef.current === "text") {
        mark.style.opacity = "0";
        caret.style.opacity = "1";
        caret.style.transform = `translate3d(${mx}px,${my}px,0) translate(-50%,-50%)`;
        for (let i = 0; i < TRAIL_COUNT; i++) {
          const node = trailRefs.current[i];
          if (node) node.style.opacity = "0";
        }
        anchorSyncedRef.current = false;
        rafId.current = requestAnimationFrame(loop);
        return;
      }

      caret.style.opacity = "0";
      mark.style.opacity = "1";

      /** 主光标必须与真实指针 (mx,my) 重合：浏览器命中检测也在此处；不能用平滑滞后否则「点对拖尾」 */
      if (!anchorSyncedRef.current) {
        anchorHist.current = Array.from({ length: TRAIL_HISTORY_MAX }, () => ({ x: mx, y: my }));
        anchorSyncedRef.current = true;
      }

      const head = anchorHist.current[0];
      if (head) {
        const jdx = mx - head.x;
        const jdy = my - head.y;
        if (jdx * jdx + jdy * jdy > POINTER_JUMP_PX * POINTER_JUMP_PX) {
          anchorHist.current = Array.from({ length: TRAIL_HISTORY_MAX }, () => ({ x: mx, y: my }));
        }
      }

      anchorHist.current.unshift({ x: mx, y: my });
      if (anchorHist.current.length > TRAIL_HISTORY_MAX) {
        anchorHist.current.pop();
      }

      /** 居中由 .uniflo-cursor-mark 的 48×48 与负 margin 承担，避免 translate(-50%,-50%) 套在 1px 盒子上导致整图偏到右下 */
      mark.style.transform = `translate3d(${mx}px,${my}px,0)`;

      const hist = anchorHist.current;
      for (let i = 0; i < TRAIL_COUNT; i++) {
        const node = trailRefs.current[i];
        if (!node) continue;
        const idx = TRAIL_HISTORY_SKIP + i * TRAIL_STRIDE;
        const p = hist[idx];
        const fallback = hist[hist.length - 1] ?? { x: mx, y: my };
        const q = p ?? fallback;
        const fade = 1 - i / TRAIL_COUNT;
        const baseOp = 0.12 + fade * 0.62;
        const dist = Math.hypot(q.x - mx, q.y - my);
        const sep =
          dist <= TRAIL_CORE_GUARD_PX ? 0 : Math.min(1, (dist - TRAIL_CORE_GUARD_PX) / TRAIL_CORE_SOFT_PX);
        node.style.opacity = String(baseOp * sep);
        node.style.transform = `translate3d(${q.x}px,${q.y}px,0) translate(-50%,-50%) scale(${0.28 + fade * 0.62})`;
      }

      rafId.current = requestAnimationFrame(loop);
    };

    rafId.current = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(rafId.current);
  }, []);

  useEffect(() => {
    const onMove = (e: MouseEvent) => {
      mouse.current.x = e.clientX;
      mouse.current.y = e.clientY;
    };
    const onEnter = () => {
      visibleRef.current = true;
      const c = containerRef.current;
      if (c) c.style.opacity = "1";
    };
    const onLeave = () => {
      visibleRef.current = false;
      anchorSyncedRef.current = false;
      const c = containerRef.current;
      if (c) c.style.opacity = "0";
    };
    const onDown = () => {
      markInnerRef.current?.classList.add("is-click");
    };
    const onUp = () => {
      markInnerRef.current?.classList.remove("is-click");
    };

    window.addEventListener("mousemove", onMove, { passive: true });
    document.addEventListener("mouseenter", onEnter);
    document.addEventListener("mouseleave", onLeave);
    window.addEventListener("mousedown", onDown);
    window.addEventListener("mouseup", onUp);

    return () => {
      window.removeEventListener("mousemove", onMove);
      document.removeEventListener("mouseenter", onEnter);
      document.removeEventListener("mouseleave", onLeave);
      window.removeEventListener("mousedown", onDown);
      window.removeEventListener("mouseup", onUp);
    };
  }, []);

  const detectState = useCallback((el: HTMLElement): CursorState => {
    if (
      el.closest(
        'input[type="text"], input[type="email"], input[type="password"], input[type="search"], input[type="number"], input[type="url"], input[type="tel"], textarea, [contenteditable="true"]',
      )
    )
      return "text";
    if (
      el.closest(
        "a, button, [role='button'], label, select, summary, .cursor-pointer, [data-cursor-hover]",
      ) &&
      !el.closest("[disabled], [aria-disabled='true']")
    )
      return "hover";
    return "default";
  }, []);

  useEffect(() => {
    const inner = markInnerRef.current;

    const onOver = (e: MouseEvent) => {
      const target = e.target as HTMLElement;
      if (!target || !inner) return;

      const next = detectState(target);
      const prev = stateRef.current;
      if (next === prev) return;
      stateRef.current = next;

      inner.classList.toggle("is-hover", next === "hover");
    };

    const onOut = () => {
      const prev = stateRef.current;
      if (prev === "default") return;
      stateRef.current = "default";
      inner?.classList.remove("is-hover");
    };

    document.addEventListener("mouseover", onOver, { passive: true });
    document.addEventListener("mouseout", onOut, { passive: true });

    return () => {
      document.removeEventListener("mouseover", onOver);
      document.removeEventListener("mouseout", onOut);
    };
  }, [detectState]);

  return (
    <div ref={containerRef} aria-hidden="true" className="uniflo-cursor-system">
      {Array.from({ length: TRAIL_COUNT }, (_, i) => (
        <div
          key={i}
          ref={(el) => {
            trailRefs.current[i] = el;
          }}
          className="uniflo-cursor-trail-dot"
        />
      ))}
      <div
        ref={markRef}
        className="uniflo-cursor-mark"
        style={{ width: MARK_SIZE, height: MARK_SIZE, marginLeft: -MARK_SIZE / 2, marginTop: -MARK_SIZE / 2 }}
      >
        <div ref={markInnerRef} className="uniflo-cursor-mark-inner">
          <BrandLogoCursorMark size={MARK_SIZE} />
        </div>
      </div>
      <div ref={textCaretRef} className="uniflo-cursor-text-caret" />
    </div>
  );
}
