import type { Metrics, ToolCall } from "../../lib/api/types";
import { de } from "../../lib/format";

/**
 * Traduit un appel d'outil de l'agent (tools.py) en phrase lisible :
 * get_figure(ALPHA, resultat_net, 2024) → « Recherche du résultat net d'ALPHA (2024)… ».
 */

/** Postes avec leur article, pour une phrase naturelle ; les autres reprennent le libellé de /metrics. */
const ITEMS: Record<string, string> = {
  total_actifs: "du total des actifs",
  capitaux_propres: "des capitaux propres",
  capitaux_propres_groupe: "des capitaux propres part du groupe",
  interets_minoritaires_bilan: "des intérêts minoritaires",
  total_passifs: "du total des passifs",
  total_cp_passifs: "du total des capitaux propres et des passifs",
  capital_social: "du capital social",
  creances_clientele: "des créances sur la clientèle",
  depots_clientele: "des dépôts de la clientèle",
  revenus: "des revenus",
  total_produits_exploitation: "des produits d'exploitation",
  resultat_exploitation: "du résultat d'exploitation",
  resultat_net: "du résultat net",
  resultat_net_groupe: "du résultat net part du groupe",
  resultat_apres_modifications: "du résultat après modifications comptables",
  pnb: "du produit net bancaire",
  frais_personnel: "des frais de personnel",
  charges_generales: "des charges générales d'exploitation",
  dotations_amortissements_immobilisations: "des dotations aux amortissements",
};

const RATIOS: Record<string, string> = {
  marge_nette: "de la marge nette",
  rentabilite_capitaux_propres: "de la rentabilité des capitaux propres",
  endettement: "du ratio d'endettement",
  croissance_revenus: "de la croissance des revenus",
  croissance_resultat_net: "de la croissance du résultat net",
  croissance_pnb: "de la croissance du produit net bancaire",
  coefficient_exploitation: "du coefficient d'exploitation",
};

const str = (v: unknown): string | undefined => (typeof v === "string" && v.trim() ? v.trim() : undefined);
const year = (v: unknown): string | undefined =>
  typeof v === "number" || (typeof v === "string" && /^\d{4}$/.test(v)) ? String(v) : undefined;

function lower(label: string): string {
  return label.charAt(0).toLowerCase() + label.slice(1);
}

function metricLabel(key: string, metrics?: Metrics): string {
  const label = metrics?.postes[key] ?? metrics?.ratios[key]?.libelle;
  return label ? lower(label) : key.replaceAll("_", " ");
}

/** « de la marge nette » → « marge nette ». */
function withoutArticle(phrase: string): string {
  return phrase.replace(/^(du|des|de la|de l') ?/, "");
}

function scope(company?: string, y?: string): string {
  return `${company ? ` ${de(company)}` : ""}${y ? ` (${y})` : ""}`;
}

export function describeToolCall({ name, arguments: args }: ToolCall, metrics?: Metrics): string {
  const company = str(args.company);
  const y = year(args.year);
  switch (name) {
    case "list_companies":
      return "Consultation de la liste des sociétés…";
    case "list_metrics":
      return "Consultation des postes et des ratios disponibles…";
    case "get_figure": {
      const item = str(args.item);
      const what = item ? (ITEMS[item] ?? `du poste « ${metricLabel(item, metrics)} »`) : "d'un chiffre publié";
      return `Recherche ${what}${scope(company, y)}…`;
    }
    case "compute_ratio": {
      const ratio = str(args.ratio);
      const what = ratio ? (RATIOS[ratio] ?? `du ratio « ${metricLabel(ratio, metrics)} »`) : "d'un ratio";
      return `Calcul ${what}${scope(company, y)}…`;
    }
    case "compare": {
      const list = Array.isArray(args.companies) ? args.companies.map(String).filter(Boolean) : [];
      const metric = str(args.metric);
      const who = list.length ? ` ${de(list.join(", "))}` : "";
      const known = metric ? (RATIOS[metric] ?? ITEMS[metric]) : undefined;
      const label = metric ? (known ? withoutArticle(known) : metricLabel(metric, metrics)) : "";
      const what = label ? ` : ${label}` : "";
      return `Comparaison${who}${what}${y ? ` (${y})` : ""}…`;
    }
    case "search_documents": {
      const query = str(args.query);
      return `Recherche${query ? ` de « ${query} »` : ""} dans les documents${company ? ` ${de(company)}` : ""}…`;
    }
    default:
      return `Appel de l'outil ${name}…`;
  }
}
