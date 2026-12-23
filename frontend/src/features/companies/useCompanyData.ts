import { useQueries } from "@tanstack/react-query";

import { queries } from "../../lib/api/queries";
import type { BasisParam, Figure, Ratio } from "../../lib/api/types";

export interface FigurePair {
  item: string;
  label: string;
  current: Figure | null;
  previous: Figure | null;
}

/**
 * Tous les postes d'une société pour l'exercice N et N-1 (lu en comparatif dans les états de N).
 * Une requête par poste et par exercice : l'API n'expose pas de route groupée.
 */
export function useCompanyFigures(code: string, year: number | undefined, basis: BasisParam, postes: Record<string, string>) {
  const items = Object.keys(postes);
  return useQueries({
    queries: items.flatMap((item) =>
      [year, year === undefined ? undefined : year - 1].map((y) => ({
        ...queries.publishedFigure(code, item, y ?? 0, basis),
        enabled: y !== undefined,
      })),
    ),
    combine: (results) => {
      const pairs: FigurePair[] = items.map((item, i) => ({
        item,
        label: postes[item] ?? item,
        current: results[2 * i]?.data ?? null,
        previous: results[2 * i + 1]?.data ?? null,
      }));
      return {
        pairs: pairs.filter((p) => p.current || p.previous),
        isPending: results.some((r) => r.isPending && r.fetchStatus !== "idle"),
        error: results.find((r) => r.error)?.error ?? null,
        refetch: () => results.forEach((r) => void r.refetch()),
      };
    },
  });
}

/** Les ratios de la société ; ceux qui ne s'appliquent pas à son format (banque/entreprise) sont écartés. */
export function useCompanyRatios(code: string, year: number | undefined, basis: BasisParam, ratioKeys: string[]) {
  return useQueries({
    queries: ratioKeys.map((key) => ({ ...queries.ratio(code, key, year ?? 0, basis), enabled: year !== undefined })),
    combine: (results) => ({
      ratios: results
        .map((r) => r.data)
        .filter((r): r is Ratio => !!r && !r.error?.startsWith("ratio non pertinent")),
      isPending: results.some((r) => r.isPending && r.fetchStatus !== "idle"),
      error: results.find((r) => r.error)?.error ?? null,
    }),
  });
}

/** Postes mis en avant : le PNB remplace les revenus pour une banque. */
export function headlineItems(pairs: FigurePair[]): FigurePair[] {
  const has = (k: string) => pairs.some((p) => p.item === k);
  const keys = [has("pnb") ? "pnb" : "revenus", "resultat_net", "total_actifs", "capitaux_propres"];
  return keys.map((k) => pairs.find((p) => p.item === k)).filter((p): p is FigurePair => !!p);
}
