import { useQuery } from "@tanstack/react-query";
import { Link, useParams, useSearchParams } from "react-router";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { niceScale } from "../../components/charts/niceScale";
import { useChartTheme } from "../../components/charts/useChartTheme";
import { SourceButton } from "../../components/source/SourceButton";
import { cx } from "../../components/ui/cx";
import { ErrorNotice } from "../../components/ui/ErrorNotice";
import { Badge, Card, EmptyState, Field, PageHeader, Select, Skeleton } from "../../components/ui/primitives";
import { queries } from "../../lib/api/queries";
import type { BasisParam, Ratio } from "../../lib/api/types";
import { formatDt, formatDtCompact, formatPercent, variation } from "../../lib/format";
import { headlineItems, useCompanyFigures, useCompanyRatios, type FigurePair } from "./useCompanyData";

const BASES: { value: BasisParam; label: string }[] = [
  { value: "auto", label: "Automatique" },
  { value: "consolidated", label: "Consolidée" },
  { value: "individual", label: "Individuelle" },
];

function Delta({ pair }: { pair: FigurePair }) {
  if (!pair.current || !pair.previous) return <span className="text-muted">—</span>;
  const v = variation(pair.current.value_dt, pair.previous.value_dt);
  if (v === null) return <span className="text-muted">—</span>;
  return (
    <span className={cx("tabular-nums", v >= 0 ? "text-accent-strong" : "text-danger")}>
      {v >= 0 ? "+" : ""}
      {formatPercent(v)}
    </span>
  );
}

function KeyFigure({ pair, code }: { pair: FigurePair; code: string }) {
  const f = pair.current;
  return (
    <Card className="p-4 sm:p-5">
      <p className="truncate text-sm text-muted" title={pair.label}>
        {pair.label}
      </p>
      <p className="mt-2 text-xl font-semibold sm:text-2xl tracking-tight text-ink tabular-nums">
        {f ? formatDtCompact(f.value_dt) : "—"}
        {f && <span className="ml-1 text-sm font-normal text-muted">DT</span>}
      </p>
      <div className="mt-3 flex items-center justify-between text-xs">
        <span>
          <Delta pair={pair} /> <span className="text-muted">sur un an</span>
        </span>
        {f && <SourceButton source={f.source} title={pair.label} company={code} fiscalYear={f.fiscal_year} />}
      </div>
    </Card>
  );
}

function FiguresChart({ pairs, year }: { pairs: FigurePair[]; year: number }) {
  const theme = useChartTheme();
  const data = pairs.map((p) => ({ label: p.label, N: p.current?.value_dt, N1: p.previous?.value_dt }));
  const scale = niceScale(data.flatMap((d) => [d.N ?? 0, d.N1 ?? 0]));
  return (
    <div className="h-72" role="img" aria-label={`Graphique : ${pairs.map((p) => p.label).join(", ")}, ${year - 1} et ${year}`}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 8 }} barGap={4}>
          <CartesianGrid vertical={false} stroke={theme.grid} />
          <XAxis dataKey="label" tick={{ fill: theme.axis, fontSize: 12 }} tickLine={false} axisLine={{ stroke: theme.grid }} />
          <YAxis domain={scale.domain} ticks={scale.ticks} tickFormatter={formatDtCompact} tick={{ fill: theme.axis, fontSize: 12 }} tickLine={false} axisLine={false} width={64} />
          <Tooltip
            cursor={{ fill: theme.grid, opacity: 0.4 }}
            formatter={(value) => (typeof value === "number" ? formatDt(value) : String(value ?? "—"))}
            contentStyle={{ background: theme.surface, border: `1px solid ${theme.grid}`, borderRadius: 10, fontSize: 13, color: theme.ink }}
            labelStyle={{ color: theme.ink, fontWeight: 600 }}
          />
          <Legend wrapperStyle={{ fontSize: 12, color: theme.axis }} iconType="circle" iconSize={8} />
          <Bar dataKey="N1" name={`${year - 1} (comparatif)`} fill={theme.secondary} radius={[4, 4, 0, 0]} maxBarSize={40} />
          <Bar dataKey="N" name={String(year)} fill={theme.primary} radius={[4, 4, 0, 0]} maxBarSize={40} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

function RatioCard({
  ratio,
  description,
  code,
  postes,
}: {
  ratio: Ratio;
  description?: string;
  code: string;
  postes: Record<string, string>;
}) {
  return (
    <Card className="flex flex-col p-5">
      <p className="text-sm font-medium text-ink">{ratio.label}</p>
      {ratio.error ? (
        <p className="mt-2 text-sm text-muted">{ratio.error}</p>
      ) : (
        <p className="mt-2 text-2xl font-semibold tracking-tight text-ink tabular-nums">{ratio.formatted}</p>
      )}
      <p className="mt-1 font-mono text-[0.7rem] text-muted">{ratio.formula}</p>
      {description && <p className="mt-3 text-xs leading-relaxed text-muted">{description}</p>}
      {ratio.inputs.length > 0 && (
        <ul className="mt-auto space-y-1 border-t border-line pt-3 text-xs">
          {ratio.inputs.map((input, i) => (
            <li key={i} className="flex items-center justify-between gap-2">
              <span className="truncate text-muted">
                {postes[input.item] ?? input.item} {input.fiscal_year}
              </span>
              <span className="flex items-center gap-1">
                <span className="text-ink-soft tabular-nums">{formatDtCompact(input.value_dt)}</span>
                {input.source && (
                  <SourceButton source={input.source} title={ratio.label} company={code} fiscalYear={input.fiscal_year} />
                )}
              </span>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

export function CompanyPage() {
  const { code = "" } = useParams();
  const [params, setParams] = useSearchParams();
  const companies = useQuery(queries.companies());
  const metrics = useQuery(queries.metrics());

  const company = companies.data?.find((c) => c.code.toLowerCase() === code.toLowerCase());
  const years = [...(company?.fiscal_years ?? [])].sort((a, b) => b - a);
  const requested = Number(params.get("annee"));
  const year = years.includes(requested) ? requested : years[0];
  const basis = (BASES.find((b) => b.value === params.get("base"))?.value ?? "auto") as BasisParam;
  const companyCode = company?.code ?? code;

  const figures = useCompanyFigures(companyCode, company ? year : undefined, basis, metrics.data?.postes ?? {});
  const ratioKeys = Object.keys(metrics.data?.ratios ?? {});
  const ratios = useCompanyRatios(companyCode, company ? year : undefined, basis, ratioKeys);

  const setParam = (key: string, value: string) =>
    setParams((p) => {
      p.set(key, value);
      return p;
    });

  if (companies.error || metrics.error) {
    return <ErrorNotice error={companies.error ?? metrics.error} onRetry={() => void companies.refetch()} />;
  }
  if (companies.isPending || metrics.isPending) return <Skeleton className="h-96 rounded-xl" />;
  if (!company) {
    return (
      <EmptyState title={`Société inconnue : ${code}`}>
        <Link to="/societes" className="text-accent hover:underline">
          Voir les sociétés disponibles
        </Link>
      </EmptyState>
    );
  }

  const headline = headlineItems(figures.pairs);
  const actualBasis = figures.pairs.find((p) => p.current)?.current?.basis;

  return (
    <>
      <PageHeader
        eyebrow={
          <div className="flex items-center gap-2 text-sm">
            <Link to="/societes" className="text-muted hover:text-ink">
              Sociétés
            </Link>
            <span className="text-line-strong">/</span>
            <span className="font-mono text-xs font-semibold tracking-wider text-accent">{company.code}</span>
          </div>
        }
        title={company.name}
        description={
          <>
            {company.sector}
            {actualBasis && <> · états {actualBasis === "consolidated" ? "consolidés" : "individuels"}</>}
          </>
        }
        actions={
          <>
            <Field label="Exercice">
              <Select value={year} onChange={(e) => setParam("annee", e.target.value)}>
                {years.map((y) => (
                  <option key={y} value={y}>
                    {y}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Base">
              <Select value={basis} onChange={(e) => setParam("base", e.target.value)}>
                {BASES.map((b) => (
                  <option key={b.value} value={b.value}>
                    {b.label}
                  </option>
                ))}
              </Select>
            </Field>
          </>
        }
      />

      {figures.error && <ErrorNotice error={figures.error} onRetry={figures.refetch} />}

      {figures.isPending ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 4 }, (_, i) => (
            <Skeleton key={i} className="h-32 rounded-xl" />
          ))}
        </div>
      ) : figures.pairs.length === 0 ? (
        <EmptyState title="Aucun chiffre publié pour cet exercice et cette base">
          Essayez la base « Automatique » ou un autre exercice.
        </EmptyState>
      ) : (
        <div className="space-y-10">
          <section aria-labelledby="key-figures" className="space-y-4">
            <h2 id="key-figures" className="sr-only">
              Chiffres clés
            </h2>
            <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
              {headline.map((p) => (
                <KeyFigure key={p.item} pair={p} code={company.code} />
              ))}
            </div>
            {year !== undefined && headline.length > 0 && (
              <Card className="p-5">
                <FiguresChart pairs={headline} year={year} />
              </Card>
            )}
          </section>

          <section aria-labelledby="ratios" className="space-y-4">
            <div>
              <h2 id="ratios" className="font-serif text-xl text-ink">
                Ratios
              </h2>
              <p className="text-sm text-muted">Calculés par le code à partir des chiffres publiés.</p>
            </div>
            {ratios.error && <ErrorNotice error={ratios.error} />}
            {ratios.isPending ? (
              <Skeleton className="h-40 rounded-xl" />
            ) : (
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {ratios.ratios.map((r) => (
                  <RatioCard key={r.ratio} ratio={r} description={metrics.data.ratios[r.ratio]?.description} code={company.code} postes={metrics.data.postes} />
                ))}
              </div>
            )}
          </section>

          <section aria-labelledby="all-figures" className="space-y-4">
            <h2 id="all-figures" className="font-serif text-xl text-ink">
              Postes publiés
            </h2>
            <Card className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-line text-left text-xs text-muted">
                    <th scope="col" className="px-5 py-3 font-medium">
                      Poste
                    </th>
                    <th scope="col" className="px-5 py-3 text-right font-medium">
                      {year}
                    </th>
                    <th scope="col" className="px-5 py-3 text-right font-medium">
                      {year !== undefined ? year - 1 : ""} <span className="font-normal">(comparatif)</span>
                    </th>
                    <th scope="col" className="px-5 py-3 text-right font-medium">
                      Variation
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {figures.pairs.map((p) => (
                    <tr key={p.item} className="hover:bg-sunken/50">
                      <th scope="row" className="px-5 py-2.5 text-left font-normal text-ink">
                        {p.label}
                      </th>
                      {[p.current, p.previous].map((f, i) => (
                        <td key={i} className="px-5 py-2.5 text-right whitespace-nowrap">
                          {f ? (
                            <span className="inline-flex items-center gap-1">
                              <span className="text-ink-soft tabular-nums">{formatDt(f.value_dt)}</span>
                              <SourceButton source={f.source} title={p.label} company={company.code} fiscalYear={f.fiscal_year} />
                            </span>
                          ) : (
                            <span className="text-muted">—</span>
                          )}
                        </td>
                      ))}
                      <td className="px-5 py-2.5 text-right">
                        <Delta pair={p} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
            {figures.pairs.some((p) => p.current && p.current.confidence < 0.8) && (
              <Badge tone="warn">Certaines valeurs ont une confiance de lecture faible : vérifiez leur source.</Badge>
            )}
          </section>
        </div>
      )}
    </>
  );
}
