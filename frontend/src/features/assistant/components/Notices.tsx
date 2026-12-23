import { AlertIcon, ShieldIcon } from "../../../components/ui/icons";

/** Refus d'un conseil d'investissement : un encadré neutre, avec ce que l'assistant peut faire à la place. */
export function RefusalNotice({
  text,
  alternatives,
  onAsk,
}: {
  text: string;
  alternatives: string[];
  onAsk: (question: string) => void;
}) {
  return (
    <div className="rounded-xl border border-line bg-sunken/70 p-5">
      <div className="flex items-center gap-2 text-sm font-medium text-ink">
        <ShieldIcon className="size-4 text-muted" />
        Pas de conseil d'investissement
      </div>
      <p className="mt-2 text-[0.95rem] leading-7 text-ink-soft">{text}</p>
      {alternatives.length > 0 && (
        <>
          <p className="mt-4 text-xs font-medium tracking-wide text-muted uppercase">À la place, je peux</p>
          <ul className="mt-2 flex flex-col gap-1.5">
            {alternatives.map((q) => (
              <li key={q}>
                <button
                  type="button"
                  onClick={() => onAsk(q)}
                  className="w-full rounded-lg border border-line bg-surface px-3 py-2 text-left text-sm text-ink-soft transition-colors hover:border-accent/50 hover:text-ink"
                >
                  {q}
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}

/** Nombres de la réponse absents des données consultées (liste « ungrounded » de l'agent). */
export function UngroundedNotice({ numbers }: { numbers: string[] }) {
  if (numbers.length === 0) return null;
  return (
    <p className="flex items-start gap-2 text-xs leading-relaxed text-warn">
      <AlertIcon className="mt-0.5 size-3.5 shrink-0" />
      <span>
        {numbers.length > 1 ? "Ces nombres ne figurent" : "Ce nombre ne figure"} pas dans les données consultées :{" "}
        <span className="font-medium tabular-nums">{numbers.join(", ")}</span>. Vérifiez-les dans les documents sources.
      </span>
    </p>
  );
}
