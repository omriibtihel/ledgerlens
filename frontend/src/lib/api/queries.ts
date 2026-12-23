import { queryOptions } from "@tanstack/react-query";

import { ApiError } from "./client";
import { api } from "./endpoints";
import type { BasisParam } from "./types";

/** Clés et options de requête centralisées : un seul endroit pour l'invalidation et le cache. */
export const queries = {
  health: () =>
    queryOptions({
      queryKey: ["health"],
      queryFn: ({ signal }) => api.health(signal),
      refetchInterval: 30_000,
      retry: false,
      staleTime: 0,
    }),

  companies: () =>
    queryOptions({ queryKey: ["companies"], queryFn: ({ signal }) => api.companies(signal), staleTime: Infinity }),

  metrics: () =>
    queryOptions({ queryKey: ["metrics"], queryFn: ({ signal }) => api.metrics(signal), staleTime: Infinity }),

  figure: (company: string, item: string, year: number, basis: BasisParam) =>
    queryOptions({
      queryKey: ["figure", company, item, year, basis],
      queryFn: ({ signal }) => api.figure(company, item, year, basis, signal),
    }),

  /** Comme `figure`, mais un poste non publié (404) donne `null` au lieu d'une erreur. */
  publishedFigure: (company: string, item: string, year: number, basis: BasisParam) =>
    queryOptions({
      queryKey: ["figure", company, item, year, basis, "or-null"],
      queryFn: async ({ signal }) => {
        try {
          return await api.figure(company, item, year, basis, signal);
        } catch (error) {
          if (error instanceof ApiError && error.isNotFound) return null;
          throw error;
        }
      },
    }),

  ratio: (company: string, ratio: string, year: number, basis: BasisParam) =>
    queryOptions({
      queryKey: ["ratio", company, ratio, year, basis],
      queryFn: ({ signal }) => api.ratio(company, ratio, year, basis, signal),
    }),

  compare: (companies: string[], year: number, metric: string, basis: BasisParam) =>
    queryOptions({
      queryKey: ["compare", [...companies].sort(), year, metric, basis],
      queryFn: ({ signal }) => api.compare(companies, year, metric, basis, signal),
    }),

  search: (q: string, company?: string) =>
    queryOptions({
      queryKey: ["search", q, company ?? null],
      queryFn: ({ signal }) => api.search(q, company, 8, signal),
    }),
};

/** Pas de nouvel essai sur une erreur attendue (404, 400, 422) : seulement sur le réseau ou un 5xx. */
export function shouldRetry(failureCount: number, error: unknown): boolean {
  if (error instanceof ApiError && error.status >= 400 && error.status < 500) return false;
  return failureCount < 2;
}
