import type { ButtonHTMLAttributes } from "react";

import { cx } from "./cx";

type Variant = "primary" | "secondary" | "ghost" | "subtle";
/** `icon` et `icon-sm` : boutons carrés sans marge interne, pour une icône seule. */
type Size = "xs" | "sm" | "md" | "lg" | "icon" | "icon-sm";

const variants: Record<Variant, string> = {
  primary: "bg-accent text-accent-ink hover:bg-accent-strong shadow-sm",
  secondary: "bg-surface text-ink border border-line hover:border-line-strong hover:bg-sunken",
  ghost: "text-ink-soft hover:bg-sunken hover:text-ink",
  subtle: "bg-sunken text-muted",
};

const sizes: Record<Size, string> = {
  xs: "h-7 px-2 text-xs gap-1.5",
  sm: "h-8 px-3 text-sm gap-1.5",
  md: "h-10 px-4 text-sm gap-2",
  lg: "h-11 px-5 text-sm gap-2",
  icon: "size-10",
  "icon-sm": "size-8",
};

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
}

/**
 * Bouton de l'application. Les variantes et les tailles ne se recouvrent pas :
 * `className` sert à placer le bouton (marges, arrondi), pas à redéfinir sa taille
 * ou ses couleurs, car deux classes Tailwind contradictoires ne se départagent pas
 * par leur ordre dans l'attribut.
 */
export function Button({ variant = "secondary", size = "md", className, type = "button", ...props }: ButtonProps) {
  return (
    <button
      type={type}
      className={cx(
        "inline-flex shrink-0 items-center justify-center rounded-lg font-medium transition-colors [&>svg]:shrink-0",
        // l'opacité ne s'applique pas à « subtle », déjà neutre
        variant !== "subtle" && "disabled:opacity-50",
        "disabled:pointer-events-none",
        variants[variant],
        sizes[size],
        className,
      )}
      {...props}
    />
  );
}
