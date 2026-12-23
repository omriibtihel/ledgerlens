import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";

import { Button } from "../../components/ui/Button";
import { ChartIcon, DocumentIcon, PlusIcon, ShieldIcon } from "../../components/ui/icons";
import { GUARDRAIL_EXAMPLE } from "../../demo/catalog";
import { queries } from "../../lib/api/queries";
import { AssistantMessage } from "./components/AssistantMessage";
import { Composer } from "./components/Composer";
import { useConversationContext } from "./ConversationProvider";
import { starterQuestions } from "./suggestions";

const PROMISES = [
  { icon: DocumentIcon, title: "Chaque chiffre a sa page", body: "Un renvoi [n] ouvre le document et la page du PDF publié." },
  { icon: ChartIcon, title: "Ratios calculés par le code", body: "Formule affichée, données d'entrée et leurs sources." },
  { icon: ShieldIcon, title: "Pas de conseil", body: "Une demande d'achat ou de vente est refusée avant le modèle." },
];

function Welcome({ onAsk }: { onAsk: (q: string) => void }) {
  const { data: companies = [] } = useQuery(queries.companies());
  return (
    <div className="mx-auto flex max-w-3xl flex-col items-center px-5 pt-[8vh] pb-8 text-center">
      <p className="text-xs font-medium tracking-[0.18em] text-accent uppercase">Bourse de Tunis</p>
      <h1 className="mt-3 font-serif text-4xl leading-tight tracking-tight text-balance text-ink sm:text-[2.6rem]">
        Les chiffres publiés, <span className="text-accent">avec leur source.</span>
      </h1>
      <p className="mt-4 max-w-xl text-[0.95rem] leading-relaxed text-balance text-muted">
        Interrogez les états financiers des sociétés cotées. Chaque montant renvoie à la page du PDF d'où il est tiré ;
        les ratios sont calculés par le code, pas par le modèle.
      </p>
      <ul className="mt-8 grid w-full gap-3 text-left sm:grid-cols-3">
        {PROMISES.map(({ icon: Icon, title, body }) => (
          <li key={title} className="flex gap-3 rounded-xl px-1 py-1 sm:flex-col sm:gap-2">
            <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-accent-soft text-accent-strong">
              <Icon className="size-4" />
            </span>
            <span>
              <span className="block text-sm font-medium text-ink">{title}</span>
              <span className="block text-xs leading-relaxed text-muted">{body}</span>
            </span>
          </li>
        ))}
      </ul>
      <p className="mt-10 w-full text-left text-xs font-medium tracking-wide text-muted uppercase">Essayez</p>
      <div className="mt-2 grid w-full gap-2.5 sm:grid-cols-2">
        {starterQuestions(companies).map((q) => (
          <button
            key={q}
            type="button"
            onClick={() => onAsk(q)}
            className="rounded-xl border border-line bg-surface px-4 py-3 text-left text-sm text-ink-soft shadow-xs transition hover:-translate-y-px hover:border-accent/50 hover:text-ink"
          >
            {q}
          </button>
        ))}
      </div>
      <button
        type="button"
        onClick={() => onAsk(GUARDRAIL_EXAMPLE)}
        className="mt-4 inline-flex items-center gap-2 rounded-lg px-2 py-1 text-sm text-muted transition-colors hover:text-ink"
      >
        <ShieldIcon className="size-4" />
        Tester le garde-fou : <span className="text-ink-soft italic">« {GUARDRAIL_EXAMPLE} »</span>
      </button>
    </div>
  );
}

export function AssistantPage() {
  const { turns, streaming, ask, stop, reset } = useConversationContext();
  const { data: companies = [] } = useQuery(queries.companies());
  const end = useRef<HTMLDivElement>(null);
  // Réponses déjà présentes au montage (retour sur l'écran) : pas de nouveau déroulé.
  const [initialIds] = useState(() => new Set(turns.map((t) => t.id)));

  const lastTurn = turns[turns.length - 1];
  const lastSignal = lastTurn?.role === "assistant" ? `${lastTurn.id}:${lastTurn.status}:${lastTurn.steps.length}` : lastTurn?.id;
  useEffect(() => {
    end.current?.scrollIntoView?.({ behavior: "smooth", block: "end" });
  }, [lastSignal]);

  return (
    <div className="flex h-full flex-col">
      {turns.length > 0 && (
        <div className="flex items-center justify-between border-b border-line px-6 py-3">
          <h1 className="text-sm font-medium text-ink">Assistant</h1>
          <Button size="sm" variant="ghost" onClick={reset}>
            <PlusIcon className="size-3.5" />
            Nouvelle conversation
          </Button>
        </div>
      )}
      <div className="flex-1 overflow-y-auto">
        {turns.length === 0 ? (
          <Welcome onAsk={ask} />
        ) : (
          <div className="mx-auto max-w-3xl space-y-8 px-6 py-8">
            {turns.map((turn, i) => {
              if (turn.role === "user") {
                return (
                  <div key={turn.id} className="flex justify-end">
                    <p className="max-w-[85%] rounded-2xl rounded-br-md bg-sunken px-4 py-2.5 text-[0.95rem] whitespace-pre-wrap text-ink">
                      {turn.text}
                    </p>
                  </div>
                );
              }
              const prev = turns[i - 1];
              return (
                <AssistantMessage
                  key={turn.id}
                  turn={turn}
                  question={prev?.role === "user" ? prev.text : ""}
                  companies={companies}
                  onAsk={ask}
                  animate={!initialIds.has(turn.id)}
                />
              );
            })}
            <div ref={end} />
          </div>
        )}
      </div>
      <div className="bg-gradient-to-t from-canvas via-canvas to-transparent px-6 pt-2 pb-5">
        <div className="mx-auto max-w-3xl">
          <Composer onSend={ask} onStop={stop} streaming={streaming} />
          <p className="mt-2 text-center text-xs text-muted">
            Informations tirées des états financiers publiés. Ni conseil d'investissement, ni recommandation.
          </p>
        </div>
      </div>
    </div>
  );
}
