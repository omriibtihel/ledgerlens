import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { Link } from "react-router";

import { ErrorNotice } from "../../components/ui/ErrorNotice";
import { SearchIcon } from "../../components/ui/icons";
import { Badge, EmptyState, PageHeader, Skeleton } from "../../components/ui/primitives";
import { queries } from "../../lib/api/queries";

function normalize(s: string): string {
  return s.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();
}

export function CompaniesPage() {
  const { data, isPending, error, refetch } = useQuery(queries.companies());
  const [filter, setFilter] = useState("");
  const companies = useMemo(() => {
    const f = normalize(filter.trim());
    return (data ?? []).filter((c) => !f || normalize(`${c.code} ${c.name} ${c.sector}`).includes(f));
  }, [data, filter]);

  return (
    <>
      <PageHeader
        title="Sociétés"
        description="Sociétés dont les états financiers ont été ingérés. Chaque fiche présente les chiffres publiés et les ratios calculés, avec leur source."
        actions={
          <label className="relative block">
            <span className="sr-only">Filtrer les sociétés</span>
            <SearchIcon className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted" />
            <input
              type="search"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
              placeholder="Code, nom ou secteur"
              className="h-9 w-64 rounded-lg border border-line bg-surface pr-3 pl-9 text-sm text-ink placeholder:text-muted focus:border-accent focus:outline-none"
            />
          </label>
        }
      />
      {error ? (
        <ErrorNotice error={error} onRetry={() => void refetch()} />
      ) : isPending ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 3 }, (_, i) => (
            <Skeleton key={i} className="h-32 rounded-xl" />
          ))}
        </div>
      ) : companies.length === 0 ? (
        <EmptyState title={data?.length ? "Aucune société ne correspond" : "Aucune société chargée"}>
          {!data?.length && (
            <>
              Chargez des données avec <code>python scripts/seed_demo.py</code> ou <code>ledgerlens ingest-manifest</code>.
            </>
          )}
        </EmptyState>
      ) : (
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {companies.map((c) => (
            <li key={c.code}>
              <Link
                to={`/societes/${encodeURIComponent(c.code)}`}
                className="group flex h-full flex-col rounded-xl border border-line bg-surface p-5 transition hover:-translate-y-px hover:border-accent/50 hover:shadow-sm"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs font-semibold tracking-wider text-accent">{c.code}</span>
                  <span className="text-muted transition-transform group-hover:translate-x-0.5" aria-hidden="true">
                    →
                  </span>
                </div>
                <p className="mt-2 font-serif text-lg leading-snug text-ink">{c.name}</p>
                <p className="mt-0.5 text-sm text-muted">{c.sector}</p>
                <div className="mt-auto flex flex-wrap gap-1.5 pt-4">
                  {c.fiscal_years.map((y) => (
                    <Badge key={y}>Exercice {y}</Badge>
                  ))}
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
