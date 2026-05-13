export function Toggle({
  checked,
  onChange,
  disabled,
  ariaLabel,
}: {
  checked: boolean;
  onChange: (v: boolean) => void;
  disabled?: boolean;
  ariaLabel?: string;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={ariaLabel}
      disabled={disabled}
      dir="ltr"
      onClick={() => onChange(!checked)}
      className={[
        "relative inline-flex h-7 w-12 shrink-0 rounded-full border transition-colors duration-200 ease-in-out",
        checked
          ? "border-[#24368f] bg-[#2436bd]"
          : "border-warmBorder bg-[rgba(255,250,246,0.26)] dark:border-warmBorder/20 dark:bg-night-soft",
        disabled ? "cursor-not-allowed opacity-50" : "",
      ].join(" ")}
    >
      <span
        aria-hidden
        className={[
          "pointer-events-none absolute left-0.5 top-0.5 h-6 w-6 rounded-full bg-[rgba(255,250,246,0.34)] shadow transition-transform duration-200 ease-in-out",
          checked ? "translate-x-5" : "translate-x-0",
        ].join(" ")}
      />
    </button>
  );
}
