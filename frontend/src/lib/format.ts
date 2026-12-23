/** Affichage des montants et des métadonnées de source, aligné sur le back-end (format_dt). */

const NNBSP = " "; // espace fine insécable, séparateur de milliers en français

/** « 1 396 203 653 DT », comme ledgerlens.extraction.amounts.format_dt. */
export function formatDt(value: number): string {
  const sign = value < 0 ? "-" : "";
  return `${sign}${Math.abs(Math.round(value)).toString().replace(/\B(?=(\d{3})+(?!\d))/g, NNBSP)}${NNBSP}DT`;
}

const compactFormatter = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 });

/** Montant abrégé pour les axes de graphique : « 1,4 Md », « 296,4 M », « 98,6 k ». */
export function formatDtCompact(value: number): string {
  const abs = Math.abs(value);
  const [div, unit] =
    abs >= 1e9 ? [1e9, " Md"] : abs >= 1e6 ? [1e6, " M"] : abs >= 1e3 ? [1e3, " k"] : [1, ""];
  return `${compactFormatter.format(value / div)}${unit}`;
}

/** « 20,3 % », comme RatioResult.as_percent. */
export function formatPercent(value: number, digits = 1): string {
  return `${(value * 100).toFixed(digits).replace(".", ",")}${NNBSP}%`;
}

/** Variation relative entre deux exercices, ou null si elle n'a pas de sens. */
export function variation(current: number, previous: number): number | null {
  if (previous === 0) return null;
  return (current - previous) / Math.abs(previous);
}

export function scaleLabel(scale: number): string {
  switch (scale) {
    case 1:
      return "en dinars";
    case 1000:
      return "en milliers de dinars";
    case 1_000_000:
      return "en millions de dinars";
    default:
      return `× ${scale.toLocaleString("fr-FR")}`;
  }
}

export function basisLabel(basis: string): string {
  if (basis === "consolidated") return "Consolidée";
  if (basis === "individual") return "Individuelle";
  return basis;
}

export function methodLabel(method: string): string {
  return method === "ocr" ? "OCR (lecture d'image, à vérifier)" : "Texte du PDF";
}

/** Lien vers le PDF à la bonne page, seulement pour une URL web (les PDF de démonstration sont en demo://). */
export function pdfPageUrl(url: string, page: number): string | null {
  if (!/^https?:\/\//i.test(url)) return null;
  return `${url.split("#")[0]}#page=${page}`;
}

/** « de ALPHA » → « d'ALPHA » devant une voyelle. */
export function de(name: string): string {
  return /^[aeiouyàâäéèêëîïôöùûü]/i.test(name) ? `d'${name}` : `de ${name}`;
}
