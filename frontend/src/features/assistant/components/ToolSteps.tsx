import { useQuery } from "@tanstack/react-query";

import { CheckIcon } from "../../../components/ui/icons";
import { Spinner } from "../../../components/ui/primitives";
import { queries } from "../../../lib/api/queries";
import type { ToolCall } from "../../../lib/api/types";
import { describeToolCall } from "../toolLabels";

function StepList({ steps, running }: { steps: ToolCall[]; running: boolean }) {
  const { data: metrics } = useQuery(queries.metrics());
  return (
    <ol className="space-y-1.5">
      {steps.map((step, i) => {
        const current = running && i === steps.length - 1;
        return (
          <li key={i} className="flex animate-fade-in items-center gap-2.5 text-sm">
            <span className="flex size-4 items-center justify-center">
              {current ? <Spinner /> : <CheckIcon className="size-3.5 text-accent" />}
            </span>
            <span className={current ? "text-ink" : "text-muted"}>{describeToolCall(step, metrics)}</span>
          </li>
        );
      })}
    </ol>
  );
}

/** Étapes de l'agent : en direct pendant la recherche, repliées une fois la réponse obtenue. */
export function ToolSteps({ steps, running }: { steps: ToolCall[]; running: boolean }) {
  if (running) {
    return (
      <div aria-live="polite" className="rounded-xl border border-line bg-surface px-4 py-3">
        {steps.length === 0 ? (
          <p className="flex items-center gap-2.5 text-sm text-ink">
            <Spinner />
            Analyse de la question…
          </p>
        ) : (
          <StepList steps={steps} running />
        )}
      </div>
    );
  }
  if (steps.length === 0) return null;
  return (
    <details className="group text-sm">
      <summary className="inline-flex cursor-pointer list-none items-center gap-1.5 rounded-md text-xs text-muted select-none hover:text-ink-soft">
        <CheckIcon className="size-3.5 text-accent" />
        {steps.length} étape{steps.length > 1 ? "s" : ""} de recherche
        <span className="transition-transform group-open:rotate-90" aria-hidden="true">
          ›
        </span>
      </summary>
      <div className="mt-2 border-l border-line pl-3">
        <StepList steps={steps} running={false} />
      </div>
    </details>
  );
}
