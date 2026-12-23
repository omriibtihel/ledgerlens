import { apiGet } from "./client";
import type { BasisParam, Company, CompareRow, Figure, Metrics, Ratio, SearchHit } from "./types";

/** Un appel par route GET de l'API ; les requêtes TanStack sont dans queries.ts. */
export const api = {
  health: (signal?: AbortSignal) => apiGet<{ status: string }>("/health", undefined, signal),

  companies: (signal?: AbortSignal) => apiGet<Company[]>("/companies", undefined, signal),

  metrics: (signal?: AbortSignal) => apiGet<Metrics>("/metrics", undefined, signal),

  figure: (company: string, item: string, year: number, basis: BasisParam = "auto", signal?: AbortSignal) =>
    apiGet<Figure>(
      `/companies/${encodeURIComponent(company)}/figures/${encodeURIComponent(item)}`,
      { year, basis },
      signal,
    ),

  ratio: (company: string, ratio: string, year: number, basis: BasisParam = "auto", signal?: AbortSignal) =>
    apiGet<Ratio>(`/companies/${encodeURIComponent(company)}/ratios/${encodeURIComponent(ratio)}`, { year, basis }, signal),

  compare: (companies: string[], year: number, metric: string, basis: BasisParam = "auto", signal?: AbortSignal) =>
    apiGet<CompareRow[]>("/compare", { companies: companies.join(","), year, metric, basis }, signal),

  search: (q: string, company?: string, k = 8, signal?: AbortSignal) =>
    apiGet<SearchHit[]>("/search", { q, company, k }, signal),
};
