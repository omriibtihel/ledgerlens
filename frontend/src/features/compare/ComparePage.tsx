import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router";
import { Bar, BarChart, CartesianGrid, Cell, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { niceScale } from "../../components/charts/niceScale";
import { useChartTheme } from "../../components/charts/useChartTheme";
import { SourceButton } from "../../components/source/SourceButton";
import { cx } from "../../components/ui/cx";
import { ErrorNotice } from "../../components/ui/ErrorNotice";
import { Card, EmptyState, Field, PageHeader, Select, Skeleton } from "../../components/ui/primitives";
import { queries } from "../../lib/api/queries";
import type { BasisParam, CompareRow } from "../../lib/api/types";
import { formatDt, formatDtCompact, formatPercent } from "../../lib/format";

const MAX_COMPANIES = 5; // FinanceService.compare : 5 sociétés au plus

function CompareChart({ rows, isRatio }: { rows: CompareRow[]; isRatio: boolean }) {
  const theme = useChartTheme();
  const data = rows.filter((r) => r.value !== null).map((r) => ({ company: r.company, value: r.value as number, label: r.formatted }));
  if (data.length === 0) return null;
  const scale = niceScale(data.map((d) => d.value));
  const format = (v: number) => (isRatio ? formatPercent(v, 0) : formatDtCompact(v));
  return (
    <div style={{ height: Math.max(140, data.length * 56 + 40) }} role="img" aria-label="Graphique de comparaison">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} layout="vertical" margin={{ top: 4, right: 96, bottom: 4, left: 8 }}>
          <CartesianGrid horizontal={false} stroke={theme.grid} />
          <XAxis type="number" domain={scale.domain} ticks={scale.ticks} tickFormatter={format} tick={{ fill: theme.axis, fontSize: 12 }} tickLine={false} axisLine={false} />
          <YAxis
            type="category"
            dataKey="company"
            tick={{ fill: theme.ink, fontSize: 12, fontWeight: 600 }}
            tickLine={false}
            axisLine={false}
            width={64}
          />
          <Tooltip
            cursor={{ fill: theme.grid, opacity: 0.4 }}
            formatter={(value) => (typeof value === "number" ? (isRatio ? formatPercent(value) : formatDt(value)) : String(value))}
            contentStyle={{ background: theme.surface, border: `1px solid ${theme.grid}`, borderRadius: 10, fontSize: 13, color: theme.ink }}
          />
          <Bar dataKey="value" name="Valeur" radius={[0, 4, 4, 0]} maxBarSize={28}>
            {data.map((d, i) => (
              <Cell key={d.company} fill={theme.primary} fillOpacity={1 - i * 0.12} />
            ))}
            <LabelList
              dataKey="value"
              position="right"
              formatter={(v: unknown) => (typeof v === "number" ? (isRatio ? formatPercent(v) : formatDtCompact(v) + " DT") : "")}
              style={{ fill: theme.ink, fontSize: 12 }}
            />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function ComparePage() {
  const [params, setParams] = useSearchParams();
  const companiesQuery = useQuery(queries.companies());
  const metricsQuery = useQuery(queries.metrics());
  const companies = companiesQuery.data ?? [];
  const metrics = metricsQuery.data;

  const allYears = [...new Set(companies.flatMap((c) => c.fiscal_years))].sort((a, b) => b - a);
  const metric = params.get("indicateur") ?? "rentabilite_capitaux_propres";
  const year = Number(params.get("annee")) || allYears[0];
  const basis = (params.get("base") ?? "auto") as BasisParam;
  const selectedParam = params.get("societes");
  const selected = selectedParam !== null ? selectedParam.split(",").filter(Boolean) : companies.slice(0, MAX_COMPANIES).map((c) => c.code);

  const update = (key: string, value: string) =>
    setParams(
      (p) => {
        p.set(key, value);
        return p;
      },
      { replace: true },
    );
  const toggle = (code: string) => {
    const next = selected.includes(code) ? selected.filter((c) => c !== code) : [...selected, code].slice(0, MAX_COMPANIES);
    update("societes", next.join(","));
  };

  const isRatio = !!metrics && metric in metrics.ratios;
  const metricLabel = metrics?.ratios[metric]?.libelle ?? metrics?.postes[metric] ?? metric;
  const ready = selected.length > 0 && year !== undefined && !!metrics;
  const result = useQuery({ ...queries.compare(selected, year ?? 0, metric, basis), enabled: ready });

  if (companiesQuery.error || metricsQuery.error) {
    return <ErrorNotice error={companiesQuery.error ?? metricsQuery.error} onRetry={() => void companiesQuery.refetch()} />;
  }

  return (
    <>
      <PageHeader
        title="Comparer"
        description="Un poste ou un ratio, pour plusieurs sociétés et un même exercice. Chaque valeur garde sa source."
      />
      <Card className="mb-6 space-y-4 p-5">
        <div className="flex flex-wrap gap-4">
          <Field label="Indicateur" className="min-w-64 flex-1">
            <Select value={metric} onChange={(e) => update("indicateur", e.target.value)} disabled={!metrics}>
              {metrics && (
                <>
                  <optgroup label="Ratios">
                    {Object.entries(metrics.ratios).map(([k, r]) => (
                      <option key={k} value={k}>
                        {r.libelle}
                      </option>
                    ))}
                  </optgroup>
                  <optgroup label="Postes publiés">
                    {Object.entries(metrics.postes).map(([k, label]) => (
                      <option key={k} value={k}>
                        {label}
                      </option>
                    ))}
                  </optgroup>
                </>
              )}
            </Select>
          </Field>
          <Field label="Exercice">
            <Select value={year ?? ""} onChange={(e) => update("annee", e.target.value)}>
              {allYears.map((y) => (
                <option key={y} value={y}>
                  {y}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Base">
            <Select value={basis} onChange={(e) => update("base", e.target.value)}>
              <option value="auto">Automatique</option>
              <option value="consolidated">Consolidée</option>
              <option value="individual">Individuelle</option>
            </Select>
          </Field>
        </div>
        <fieldset>
          <legend className="mb-2 text-xs font-medium text-muted">
            Sociétés ({selected.length}/{MAX_COMPANIES})
          </legend>
          <div className="flex flex-wrap gap-2">
            {companies.map((c) => {
              const on = selected.includes(c.code);
              const disabled = !on && selected.length >= MAX_COMPANIES;
              return (
                <button
                  key={c.code}
                  type="button"
                  aria-pressed={on}
                  disabled={disabled}
                  onClick={() => toggle(c.code)}
                  title={c.name}
                  className={cx(
                    "rounded-full border px-3 py-1 text-sm transition-colors disabled:opacity-40",
                    on ? "border-accent bg-accent-soft text-accent-strong" : "border-line text-ink-soft hover:border-line-strong",
                  )}
                >
                  <span className="font-mono text-xs font-semibold">{c.code}</span>
                </button>
              );
            })}
          </div>
        </fieldset>
      </Card>

      {!ready ? (
        <EmptyState title="Choisissez au moins une société" />
      ) : result.error ? (
        <ErrorNotice error={result.error} onRetry={() => void result.refetch()} />
      ) : result.isPending ? (
        <Skeleton className="h-64 rounded-xl" />
      ) : (
        <Card className="p-5">
          <h2 className="font-serif text-xl text-ink">
            {metricLabel} <span className="text-muted">· {year}</span>
          </h2>
          {isRatio && metrics.ratios[metric] && (
            <p className="mt-1 font-mono text-xs text-muted">{metrics.ratios[metric].formule}</p>
          )}
          <div className="mt-5">
            <CompareChart rows={result.data} isRatio={isRatio} />
          </div>
          <table className="mt-6 w-full text-sm">
            <thead>
              <tr className="border-b border-line text-left text-xs text-muted">
                <th scope="col" className="py-2 font-medium">
                  Société
                </th>
                <th scope="col" className="py-2 text-right font-medium">
                  Valeur
                </th>
                <th scope="col" className="py-2 pl-4 text-right font-medium">
                  Sources
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {result.data.map((row) => (
                <tr key={row.company}>
                  <th scope="row" className="py-2.5 text-left font-mono text-xs font-semibold text-ink">
                    {row.company}
                  </th>
                  <td className="py-2.5 text-right tabular-nums">
                    {row.error ? (
                      <span className="text-muted">{row.error}</span>
                    ) : (
                      <span className="text-ink">{row.formatted ?? (row.value !== null ? formatDt(row.value) : "—")}</span>
                    )}
                  </td>
                  <td className="py-2.5 pl-4 text-right">
                    <span className="inline-flex flex-wrap justify-end gap-0.5">
                      {row.sources.map((s, i) => (
                        <SourceButton key={i} source={s} title={`${metricLabel} — ${row.company}`} company={row.company} fiscalYear={year} />
                      ))}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </>
  );
}
