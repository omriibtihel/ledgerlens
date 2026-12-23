import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useSearchParams } from "react-router";

import { Button } from "../../components/ui/Button";
import { ErrorNotice } from "../../components/ui/ErrorNotice";
import { DocumentIcon, ExternalIcon, SearchIcon } from "../../components/ui/icons";
import { Badge, Card, EmptyState, PageHeader, Select, Skeleton } from "../../components/ui/primitives";
import { queries } from "../../lib/api/queries";
import { DEMO } from "../../config";
import { DEMO_SEARCHES } from "../../demo/catalog";
import { pdfPageUrl } from "../../lib/format";
import { highlight } from "./highlight";

export function SearchPage() {
  const [params, setParams] = useSearchParams();
  const q = params.get("q") ?? "";
  const company = params.get("societe") ?? "";
  const [draft, setDraft] = useState(q);
  const companies = useQuery(queries.companies());
  const results = useQuery({ ...queries.search(q, company || undefined), enabled: q.trim().length >= 2 });

  const search = (text: string) => {
    const next = new URLSearchParams();
    if (text.trim()) next.set("q", text.trim());
    if (company) next.set("societe", company);
    setParams(next);
  };
  const submit = (e: FormEvent) => {
    e.preventDefault();
    search(draft);
  };

  return (
    <>
      <PageHeader
        title="Documents"
        description="Recherche plein texte dans les états financiers et leurs notes : explications, méthodes comptables, événements."
      />
      <form onSubmit={submit} className="mb-8 flex flex-wrap gap-3" role="search">
        <label className="relative min-w-64 flex-1">
          <span className="sr-only">Rechercher</span>
          <SearchIcon className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 text-muted" />
          <input
            type="search"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            placeholder="ex. dividendes, provisions, produit net bancaire"
            minLength={2}
            className="h-11 w-full rounded-xl border border-line bg-surface pr-4 pl-10 text-[0.95rem] text-ink placeholder:text-muted focus:border-accent focus:outline-none"
          />
        </label>
        <label>
          <span className="sr-only">Société</span>
          <Select
            className="h-11 rounded-xl"
            value={company}
            onChange={(e) =>
              setParams((p) => {
                if (e.target.value) p.set("societe", e.target.value);
                else p.delete("societe");
                return p;
              })
            }
          >
            <option value="">Toutes les sociétés</option>
            {companies.data?.map((c) => (
              <option key={c.code} value={c.code}>
                {c.code} — {c.name}
              </option>
            ))}
          </Select>
        </label>
        <Button type="submit" variant="primary" size="lg" className="rounded-xl" disabled={draft.trim().length < 2}>
          Rechercher
        </Button>
      </form>

      {DEMO && (
        <div className="-mt-4 mb-8 flex flex-wrap items-center gap-2 text-xs text-muted">
          <span>Démo hors ligne, recherches enregistrées :</span>
          {DEMO_SEARCHES.map((term) => (
            <button
              key={term}
              type="button"
              onClick={() => {
                setDraft(term);
                search(term);
              }}
              className="rounded-full border border-line bg-surface px-2.5 py-0.5 text-ink-soft hover:border-accent/50 hover:text-ink"
            >
              {term}
            </button>
          ))}
        </div>
      )}

      {q.trim().length < 2 ? (
        <EmptyState title="Que cherchez-vous ?" icon={<DocumentIcon className="size-6" />}>
          Saisissez au moins deux caractères. Les résultats renvoient à la page du document.
        </EmptyState>
      ) : results.error ? (
        <ErrorNotice error={results.error} onRetry={() => void results.refetch()} />
      ) : results.isPending ? (
        <div className="space-y-3">
          {Array.from({ length: 3 }, (_, i) => (
            <Skeleton key={i} className="h-28 rounded-xl" />
          ))}
        </div>
      ) : results.data.length === 0 ? (
        <EmptyState title={`Aucun passage ne contient « ${q} »`}>Essayez un autre terme ou toutes les sociétés.</EmptyState>
      ) : (
        <ol className="space-y-3" aria-label="Résultats">
          {results.data.map((hit, i) => {
            const href = pdfPageUrl(hit.url, hit.page);
            return (
              <li key={`${hit.document}-${hit.page}-${i}`}>
                <Card className="p-5">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-semibold text-accent">{hit.company}</span>
                    <Badge>Exercice {hit.fiscal_year}</Badge>
                    <Badge>Page {hit.page}</Badge>
                    <span className="ml-auto flex items-center gap-2 text-xs text-muted" title="Pertinence (BM25)">
                      <span className="h-1 w-16 overflow-hidden rounded-full bg-sunken">
                        <span className="block h-full bg-accent" style={{ width: `${Math.round(Math.min(1, hit.score) * 100)}%` }} />
                      </span>
                    </span>
                  </div>
                  <p className="mt-3 text-sm leading-relaxed text-ink-soft">
                    {highlight(hit.snippet, q).map((piece, j) =>
                      piece.hit ? (
                        <mark key={j} className="rounded-sm bg-accent-soft px-0.5 text-ink">
                          {piece.text}
                        </mark>
                      ) : (
                        <span key={j}>{piece.text}</span>
                      ),
                    )}
                  </p>
                  <div className="mt-3 flex items-center justify-between gap-3 text-xs text-muted">
                    <span className="truncate">{hit.document}</span>
                    {href && (
                      <a href={href} target="_blank" rel="noreferrer noopener" className="inline-flex shrink-0 items-center gap-1 text-accent hover:underline">
                        Ouvrir la page {hit.page}
                        <ExternalIcon className="size-3" />
                      </a>
                    )}
                  </div>
                </Card>
              </li>
            );
          })}
        </ol>
      )}
    </>
  );
}
