import type { ButtonHTMLAttributes } from "react";

import { cx } from "../ui/cx";

/** Pastille de renvoi « 1 » dans le texte d'une réponse : ouvre le panneau Source. */
export function SourceChip({
  n,
  active,
  className,
  ...props
}: { n: number; active?: boolean } & ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      type="button"
      className={cx(
        "mx-0.5 inline-flex h-[1.15rem] min-w-[1.15rem] -translate-y-px items-center justify-center rounded-md px-1",
        "align-middle text-[0.68rem] font-semibold tabular-nums leading-none transition-colors",
        active
          ? "bg-accent text-accent-ink"
          : "bg-accent-soft text-accent-strong hover:bg-accent hover:text-accent-ink",
        className,
      )}
      {...props}
    >
      {n}
    </button>
  );
}
