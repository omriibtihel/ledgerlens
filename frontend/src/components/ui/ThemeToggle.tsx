import type { ComponentType, SVGProps } from "react";

import { useThemePreference, type ThemePreference } from "../../lib/theme";
import { cx } from "./cx";
import { MonitorIcon, MoonIcon, SunIcon } from "./icons";

const OPTIONS: { value: ThemePreference; label: string; icon: ComponentType<SVGProps<SVGSVGElement>> }[] = [
  { value: "light", label: "Thème clair", icon: SunIcon },
  { value: "system", label: "Thème du système", icon: MonitorIcon },
  { value: "dark", label: "Thème sombre", icon: MoonIcon },
];

/** Sélecteur clair / système / sombre (groupe de boutons radio). */
export function ThemeToggle({ className }: { className?: string }) {
  const [pref, setPref] = useThemePreference();
  return (
    <div role="radiogroup" aria-label="Thème" className={cx("inline-flex rounded-lg bg-sunken p-0.5", className)}>
      {OPTIONS.map(({ value, label, icon: Icon }) => (
        <button
          key={value}
          type="button"
          role="radio"
          aria-checked={pref === value}
          aria-label={label}
          title={label}
          onClick={() => setPref(value)}
          className={cx(
            "flex size-7 items-center justify-center rounded-md transition-colors",
            pref === value ? "bg-surface text-ink shadow-xs" : "text-muted hover:text-ink",
          )}
        >
          <Icon className="size-3.5" />
        </button>
      ))}
    </div>
  );
}
