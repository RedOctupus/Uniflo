import { useAppState } from "@/context/AppState";
import { Toggle } from "@/components/Toggle";

export function Organize({ toast }: { toast: (m: string, t?: "ok" | "err" | "info") => void }) {
  const { organizeRules, setOrganizeRule } = useAppState();

  return (
    <div className="mx-auto max-w-2xl space-y-8 text-center">
      <div>
        <h1 className="text-3xl font-bold text-ink dark:text-white">One-Click Organize</h1>
        <p className="mt-2 text-sm text-ink-muted">
          AI auto-recognizes content and sorts. Your messy drive becomes tidy instantly.
        </p>
      </div>

      <div className="rounded-2xl border border-surface-border bg-surface-card/80 p-5 text-left shadow-sm">
        <div className="flex gap-3">
          <div className="text-2xl text-brand">≡↓</div>
          <div>
            <p className="font-semibold text-ink dark:text-white">
              Current: 47 unorganized files in Downloads (3.2 GB)
            </p>
            <p className="mt-1 text-sm text-ink-muted">Last organized: 7 days ago</p>
          </div>
        </div>
      </div>

      <button
        type="button"
        className="btn-brand w-full max-w-md py-4 text-base shadow-lift"
        onClick={() => toast("演示：已触发整理任务（需后端任务队列支持）", "info")}
      >
        Start Organizing
      </button>

      <section className="text-left">
        <h2 className="mb-3 text-lg font-semibold text-ink dark:text-white">Organize Rules</h2>
        <div className="space-y-3">
          <div className="flex items-center justify-between gap-4 rounded-2xl border border-surface-border bg-white p-4 dark:bg-ink">
            <div>
              <p className="font-medium text-ink dark:text-white">By Content Topic</p>
              <p className="text-xs text-ink-muted">AI recognizes content, auto-sorts into folders</p>
            </div>
            <Toggle
              checked={organizeRules.byTopic}
              onChange={(v) => setOrganizeRule("byTopic", v)}
              ariaLabel="By topic"
            />
          </div>
          <div className="flex items-center justify-between gap-4 rounded-2xl border border-surface-border bg-white p-4 dark:bg-ink">
            <div>
              <p className="font-medium text-ink dark:text-white">By Time</p>
              <p className="text-xs text-ink-muted">Auto creates YYYY/MM directories</p>
            </div>
            <Toggle
              checked={organizeRules.byTime}
              onChange={(v) => setOrganizeRule("byTime", v)}
              ariaLabel="By time"
            />
          </div>
          <div className="flex items-center justify-between gap-4 rounded-2xl border border-surface-border bg-white p-4 dark:bg-ink">
            <div>
              <p className="font-medium text-ink dark:text-white">Auto Tag</p>
              <p className="text-xs text-ink-muted">Generates 3-5 content tags per file</p>
            </div>
            <Toggle
              checked={organizeRules.autoTag}
              onChange={(v) => setOrganizeRule("autoTag", v)}
              ariaLabel="Auto tag"
            />
          </div>
        </div>
        <button type="button" className="mt-4 text-sm font-semibold text-brand hover:underline">
          View/Edit Advanced Rules →
        </button>
      </section>
    </div>
  );
}
