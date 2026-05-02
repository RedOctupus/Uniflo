export function Integrations({ toast }: { toast: (m: string, t?: "ok" | "err" | "info") => void }) {
  return (
    <div className="mx-auto max-w-3xl space-y-8">
      <h1 className="text-2xl font-bold text-ink dark:text-white">Integrations</h1>

      <section>
        <h2 className="mb-3 text-lg font-semibold text-ink dark:text-white">Connected</h2>
        <div className="space-y-3">
          {[
            {
              name: "SkillMaps",
              type: "Skill Graph Service",
              desc: "Manage skill nodes & paths",
            },
            {
              name: "OpenClaw",
              type: "AI Agent Runtime",
              desc: "Delegate complex multi-step tasks",
            },
          ].map((s) => (
            <div
              key={s.name}
              className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-surface-border bg-white p-4 dark:bg-ink"
            >
              <div className="flex gap-3">
                <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-sky-500/15 text-lg">
                  ⬚
                </div>
                <div>
                  <p className="font-semibold text-ink dark:text-white">{s.name}</p>
                  <p className="text-xs text-brand">{s.type}</p>
                  <p className="text-xs text-ink-muted">{s.desc}</p>
                </div>
              </div>
              <div className="flex flex-col items-end gap-2">
                <span className="rounded-full bg-success/15 px-2 py-0.5 text-xs font-semibold text-success">
                  Connected
                </span>
                <div className="flex gap-2 text-sm font-semibold text-brand">
                  <button type="button" className="hover:underline" onClick={() => toast("Config", "info")}>
                    Config
                  </button>
                  <button type="button" className="hover:underline" onClick={() => toast("Disconnect", "info")}>
                    Disconnect
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section>
        <h2 className="mb-3 text-lg font-semibold text-ink dark:text-white">Available</h2>
        <div className="space-y-3">
          {[
            { name: "Manus", t: "General AI Agent", d: "Automate complex workflows" },
            { name: "Hermes", t: "Message Routing", d: "Cross-platform message sync" },
          ].map((s) => (
            <div
              key={s.name}
              className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-surface-border bg-surface-card/60 p-4"
            >
              <div>
                <p className="font-semibold text-ink dark:text-white">{s.name}</p>
                <p className="text-xs text-ink-muted">{s.t}</p>
                <p className="text-xs text-ink-muted">{s.d}</p>
              </div>
              <div className="flex flex-col items-end gap-2">
                <span className="text-xs font-medium text-ink-muted">Not Connected</span>
                <button
                  type="button"
                  className="btn-brand !py-2 !px-4"
                  onClick={() => toast(`连接 ${s.name}（演示）`, "info")}
                >
                  Connect
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="rounded-2xl border border-surface-border bg-white p-5 dark:bg-ink">
        <h2 className="text-lg font-semibold text-ink dark:text-white">API Management</h2>
        <button
          type="button"
          className="mt-3 flex w-full items-center justify-between rounded-xl border border-surface-border px-4 py-3 text-left hover:border-brand/40"
          onClick={() => toast("API Keys 管理（演示）", "info")}
        >
          <div>
            <p className="font-medium text-ink dark:text-white">API Keys</p>
            <p className="text-xs text-ink-muted">Manage access keys for all third-party services</p>
          </div>
          <span className="text-ink-muted">→</span>
        </button>
      </section>
    </div>
  );
}
