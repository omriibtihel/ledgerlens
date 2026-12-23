// @vitest-environment node
import { describe, expect, it } from "vitest";

import type { Metrics } from "../../lib/api/types";
import { describeToolCall } from "./toolLabels";

const metrics: Metrics = {
  postes: { nouveau_poste: "Impôt sur les bénéfices" },
  ratios: { nouveau_ratio: { libelle: "Ratio de liquidité", formule: "", description: "" } },
};

describe("describeToolCall", () => {
  it.each([
    [{ name: "list_companies", arguments: {} }, "Consultation de la liste des sociétés…"],
    [
      { name: "get_figure", arguments: { company: "ALPHA", item: "resultat_net", year: 2024, basis: "auto" } },
      "Recherche du résultat net d'ALPHA (2024)…",
    ],
    [
      { name: "compute_ratio", arguments: { company: "BEX", ratio: "coefficient_exploitation", year: 2024 } },
      "Calcul du coefficient d'exploitation de BEX (2024)…",
    ],
    [
      { name: "compare", arguments: { companies: ["ALPHA", "BEX"], metric: "marge_nette", year: 2024 } },
      "Comparaison d'ALPHA, BEX : marge nette (2024)…",
    ],
    [
      { name: "compare", arguments: { companies: ["ALPHA"], metric: "total_actifs", year: 2024 } },
      "Comparaison d'ALPHA : total des actifs (2024)…",
    ],
    [
      { name: "search_documents", arguments: { query: "dividendes", company: "SFBT" } },
      "Recherche de « dividendes » dans les documents de SFBT…",
    ],
    [{ name: "outil_futur", arguments: {} }, "Appel de l'outil outil_futur…"],
  ])("%o", (call, expected) => {
    expect(describeToolCall(call)).toBe(expected);
  });

  it("falls back to /metrics labels for keys it does not know", () => {
    expect(describeToolCall({ name: "get_figure", arguments: { item: "nouveau_poste", year: 2024 } }, metrics)).toBe(
      "Recherche du poste « impôt sur les bénéfices » (2024)…",
    );
    expect(describeToolCall({ name: "compute_ratio", arguments: { ratio: "nouveau_ratio" } }, metrics)).toBe(
      "Calcul du ratio « ratio de liquidité »…",
    );
  });

  it("tolerates missing or malformed arguments", () => {
    expect(describeToolCall({ name: "get_figure", arguments: { year: "abc", company: 3 } })).toBe(
      "Recherche d'un chiffre publié…",
    );
  });
});
