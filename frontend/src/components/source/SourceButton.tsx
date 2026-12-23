import type { Source } from "../../lib/api/types";
import { cx } from "../ui/cx";
import { DocumentIcon } from "../ui/icons";
import { useSourcePanel, type SourceRequest } from "./SourcePanel";

/** Petit bouton « p. 2 » qui ouvre le panneau Source d'un chiffre (tableaux, cartes). */
export function SourceButton({
  source,
  title,
  company,
  fiscalYear,
  className,
}: { source: Source } & Omit<SourceRequest, "source" | "subtitle"> & { className?: string }) {
  const { openSource, current } = useSourcePanel();
  const active = current?.source === source;
  return (
    <button
      type="button"
      onClick={() => openSource({ source, title, subtitle: source.label || undefined, company, fiscalYear })}
      aria-label={`Source : ${source.document}, page ${source.page}`}
      className={cx(
        "inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-xs tabular-nums transition-colors",
        active ? "bg-accent text-accent-ink" : "text-muted hover:bg-accent-soft hover:text-accent-strong",
        className,
      )}
    >
      <DocumentIcon className="size-3" />
      p.&nbsp;{source.page}
      {source.is_comparative && <span className="sr-only">, comparatif</span>}
    </button>
  );
}
