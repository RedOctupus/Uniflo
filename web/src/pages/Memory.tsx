import { useAppState, type MemoryKey } from "@/context/AppState";
import { Toggle } from "@/components/Toggle";
import { useSettingsOutlet } from "@/hooks/useSettingsOutlet";

const SWITCH_ROWS: { key: MemoryKey; title: string; desc: string }[] = [
  {
    key: "behavior",
    title: "Behavior",
    desc: "Remember open frequency and time habits (preference toggle, stored locally only)",
  },
  {
    key: "fileLinks",
    title: "File Links",
    desc: "Remember files frequently opened together",
  },
  {
    key: "sortPreference",
    title: "Sorting Preference",
    desc: "Remember your manual sorting habits",
  },
  {
    key: "searchHabits",
    title: "Search Habits",
    desc: "Common search terms and patterns",
  },
  {
    key: "editPreference",
    title: "Editing Preference",
    desc: "Preferences such as overwrite vs keep copies",
  },
];

const MEMORY_ROW =
  "typeless-row flex items-center justify-between gap-4 px-4 py-3.5";

export function Memory() {
  const { toast } = useSettingsOutlet();
  const { memorySwitches, setMemorySwitch, clearAllMemorySwitches } = useAppState();

  return (
    <div className="space-y-5">
      <header className="typeless-panel p-5 md:p-6">
        <h1 className="typeless-heading mt-1 text-[32px] md:text-[38px]">UniFlo Memories</h1>
      </header>

      <section className="typeless-panel p-5 md:p-6">
        <h2 className="typeless-heading text-[28px]">Memory Toggles</h2>
        <div className="space-y-3">
          {SWITCH_ROWS.map((row) => (
            <div
              key={row.key}
              className={MEMORY_ROW}
            >
              <div>
                <p className="font-medium text-ink dark:text-onDark">{row.title}</p>
                <p className="typeless-muted text-xs">{row.desc}</p>
              </div>
              <Toggle
                checked={memorySwitches[row.key]}
                onChange={(v) => setMemorySwitch(row.key, v)}
                ariaLabel={row.title}
              />
            </div>
          ))}
        </div>
      </section>

      <section className="typeless-panel p-5 md:p-6">
        <h2 className="typeless-heading text-[28px]">Remembered Habits</h2>
        <p className="typeless-panel-soft typeless-muted mt-3 border-dashed px-4 py-8 text-center text-sm">
          No server-synced items yet. In <strong className="text-ink dark:text-onDark">Chat</strong>, ask the agent to use memory-related capabilities; this page currently keeps toggle state only.
        </p>
      </section>

      <div className="typeless-danger rounded-2xl p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <span className="text-danger">◇</span>
            <p className="text-sm font-semibold text-danger">Turn off all memory toggles</p>
          </div>
          <button
            type="button"
            className="rounded-lg bg-danger px-4 py-2 text-sm font-semibold text-white transition hover:opacity-90 active:scale-[0.98]"
            onClick={() => {
              if (!window.confirm("Turn off all memory toggles?")) return;
              clearAllMemorySwitches();
              toast("All memory toggles turned off", "ok");
            }}
          >
            Turn Off All
          </button>
        </div>
      </div>
    </div>
  );
}
