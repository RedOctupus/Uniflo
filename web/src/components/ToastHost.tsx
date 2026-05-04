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
          className="pointer-events-auto max-w-sm rounded-xl border border-brand/40 bg-cream px-4 py-3 text-sm shadow-card dark:border-goldNight-muted/50 dark:bg-night-elevated dark:text-goldNight-bright"
        >
          <div className="flex items-start justify-between gap-3">
            <p
              className={
                t.tone === "err"
                  ? "text-danger dark:text-danger"
                  : t.tone === "ok"
                    ? "text-success dark:text-success"
                    : "text-ink dark:text-onDark"
              }
            >
              {t.message}
            </p>
            <button
              type="button"
              className="shrink-0 text-ink-muted hover:text-ink dark:text-onDark/55 dark:hover:text-onDark"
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
