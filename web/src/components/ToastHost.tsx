import type { ToastItem } from "@/hooks/useToast";

export function ToastHost({
  items,
  onDismiss,
}: {
  items: ToastItem[];
  onDismiss: (id: number) => void;
}) {
  return (
    <div className="pointer-events-none fixed bottom-20 right-4 z-[100] flex flex-col gap-2 md:bottom-4">
      {items.map((t) => (
        <div
          key={t.id}
          className="pointer-events-auto max-w-sm rounded-xl border border-surface-border bg-white/95 px-4 py-3 text-sm shadow-card backdrop-blur dark:bg-ink/90 dark:text-white"
        >
          <div className="flex items-start justify-between gap-3">
            <p
              className={
                t.tone === "err"
                  ? "text-danger"
                  : t.tone === "ok"
                    ? "text-success"
                    : "text-ink"
              }
            >
              {t.message}
            </p>
            <button
              type="button"
              className="text-ink-muted hover:text-ink"
              onClick={() => onDismiss(t.id)}
            >
              ×
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}
