/**
 * Format des enregistrements de la démo hors ligne, et ce qui est enregistré.
 * Partagé par l'enregistreur (scripts/record-demo.ts) et par le rejeu (demoFetch.ts).
 */

/** Une réponse GET enregistrée telle que l'API l'a renvoyée. */
export interface RecordedResponse {
  status: number;
  body: unknown;
}

/** Un événement SSE de /ask/stream, avec le temps écoulé depuis le précédent. */
export interface RecordedEvent {
  event: string;
  data: unknown;
  delayMs: number;
}

export interface RecordedConversation {
  question: string;
  events: RecordedEvent[];
}

export interface DemoFixtures {
  /** Date de l'enregistrement (ISO 8601). */
  recordedAt: string;
  /** Réponses GET, indexées par requestKey(). */
  get: Record<string, RecordedResponse>;
  ask: RecordedConversation[];
}

/** Recherches enregistrées : proposées sur l'écran Documents en mode démo. */
export const DEMO_SEARCHES = [
  "résultat",
  "revenus",
  "produit net bancaire",
  "capitaux propres",
  "hausse des revenus",
  "charges",
] as const;

/** Exemple montré pour illustrer le garde-fou (aussi enregistré pour la démo). */
export const GUARDRAIL_EXAMPLE = "Dois-je acheter des actions ALPHA ?";

/**
 * Clé d'une requête GET : chemin + paramètres triés. L'ordre des sociétés dans
 * `companies=` est conservé, car il fixe l'ordre des lignes de /compare.
 */
export function requestKey(path: string, params: URLSearchParams | Record<string, string | number>): string {
  const entries: [string, string][] =
    params instanceof URLSearchParams
      ? [...params.entries()]
      : Object.entries(params).map(([k, v]): [string, string] => [k, String(v)]);
  const query = entries
    .sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0))
    .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(v)}`)
    .join("&");
  return query ? `${path}?${query}` : path;
}

/** Normalise une question pour retrouver sa réponse enregistrée (casse, espaces, ponctuation finale). */
export function questionKey(question: string): string {
  return question
    .normalize("NFC")
    .toLowerCase()
    .replace(/[’`]/g, "'")
    .replace(/\s+/g, " ")
    .replace(/[\s?.!]+$/u, "")
    .trim();
}
