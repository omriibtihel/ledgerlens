/**
 * Contrats de l'API LedgerLens, recopiés de ledgerlens/interfaces/api/schemas.py.
 * Toute évolution côté Python doit être reportée ici (voir /docs sur l'API).
 */

export type Basis = "individual" | "consolidated";
export type BasisParam = Basis | "auto";
export type ReadMethod = "text" | "ocr";

/** SourceOut : ce qu'il faut pour vérifier un chiffre dans le PDF publié. */
export interface Source {
  document: string;
  url: string;
  page: number;
  label: string;
  printed: string;
  /** 1 = dinars, 1000 = milliers de dinars, 1 000 000 = millions de dinars. */
  scale: number;
  method: ReadMethod | (string & {});
  basis: Basis | (string & {});
  /** Chiffre de l'exercice N-1, lu dans les états de N (colonne comparative). */
  is_comparative: boolean;
}

/** Citation de l'agent : `ref` + tous les champs de SourceRef (tools.py, Citation.to_dict). */
export interface Citation extends Source {
  ref: number;
  company_code: string;
  fiscal_year: number;
}

export interface Company {
  code: string;
  name: string;
  sector: string;
  fiscal_years: number[];
}

/** GET /metrics : postes comptables (clé → libellé) et ratios. */
export interface Metrics {
  postes: Record<string, string>;
  ratios: Record<string, { libelle: string; formule: string; description: string }>;
}

export interface Figure {
  company: string;
  fiscal_year: number;
  item: string;
  label: string;
  value_dt: number;
  formatted: string;
  basis: Basis;
  confidence: number;
  source: Source;
}

export interface RatioInput {
  item: string;
  fiscal_year: number;
  value_dt: number;
  source: Source | null;
}

export interface Ratio {
  company: string;
  fiscal_year: number;
  ratio: string;
  label: string;
  formula: string;
  basis: Basis;
  value: number | null;
  formatted: string | null;
  error: string | null;
  inputs: RatioInput[];
}

export interface CompareRow {
  company: string;
  value: number | null;
  formatted: string | null;
  error: string | null;
  sources: Source[];
}

export interface SearchHit {
  company: string;
  fiscal_year: number;
  page: number;
  snippet: string;
  score: number;
  document: string;
  url: string;
}

/** Un tour de conversation renvoyé à l'API (AskIn.history, 20 au plus). */
export interface HistoryTurn {
  role: "user" | "assistant";
  content: string;
}

export interface AskRequest {
  question: string;
  history?: HistoryTurn[];
}

/** Charge utile de l'événement SSE « answer » de POST /ask/stream. */
export interface AskAnswer {
  answer: string;
  refused: boolean;
  citations: Citation[];
  ungrounded: string[];
}

/** Charge utile de l'événement SSE « tool » : un outil appelé par l'agent. */
export interface ToolCall {
  name: string;
  arguments: Record<string, unknown>;
}
