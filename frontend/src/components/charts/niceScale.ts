/**
 * Graduations « rondes » pour un axe : pas de 1, 2, 2,5 ou 5 × 10^n, zéro toujours inclus
 * (un montant ou un ratio se lit par rapport à zéro, y compris une perte).
 */
export interface Scale {
  domain: [number, number];
  ticks: number[];
}

function niceStep(raw: number): number {
  if (!Number.isFinite(raw) || raw <= 0) return 1;
  const power = 10 ** Math.floor(Math.log10(raw));
  const fraction = raw / power;
  const nice = fraction <= 1 ? 1 : fraction <= 2 ? 2 : fraction <= 2.5 ? 2.5 : fraction <= 5 ? 5 : 10;
  return nice * power;
}

export function niceScale(values: number[], count = 4): Scale {
  const finite = values.filter(Number.isFinite);
  const min = Math.min(0, ...finite);
  const max = Math.max(0, ...finite);
  if (min === max) return { domain: [0, 1], ticks: [0, 1] };
  const step = niceStep((max - min) / count);
  // arrondi pour éviter 0.30000000000000004
  const round = (v: number) => Number(v.toPrecision(12));
  const lo = round(Math.floor(min / step) * step);
  const hi = round(Math.ceil(max / step) * step);
  const ticks: number[] = [];
  for (let i = 0; lo + i * step <= hi + step / 2; i++) ticks.push(round(lo + i * step));
  return { domain: [lo, hi], ticks };
}
