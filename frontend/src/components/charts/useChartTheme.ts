import { useSyncExternalStore } from "react";

/**
 * Couleurs des graphiques lues dans les jetons CSS (index.css), pour que Recharts
 * suive le thème clair ou sombre comme le reste de l'interface.
 */
export interface ChartTheme {
  primary: string;
  secondary: string;
  grid: string;
  axis: string;
  ink: string;
  surface: string;
}

const FALLBACK: ChartTheme = {
  primary: "#0f766e",
  secondary: "#b8b2a7",
  grid: "#e4e1da",
  axis: "#6f6a62",
  ink: "#1c1a17",
  surface: "#ffffff",
};

const DARK_QUERY = "(prefers-color-scheme: dark)";
let cache: { key: string; theme: ChartTheme } | null = null;

/** Ce qui détermine les couleurs : le choix explicite (data-theme) et le réglage du système. */
function themeKey(): string {
  const systemDark = typeof window !== "undefined" && window.matchMedia?.(DARK_QUERY).matches === true;
  return `${document.documentElement.dataset.theme ?? "system"}:${systemDark}`;
}

function read(): ChartTheme {
  if (typeof document === "undefined") return FALLBACK;
  const key = themeKey();
  if (cache?.key === key) return cache.theme;
  const style = getComputedStyle(document.documentElement);
  const v = (name: string, fallback: string) => style.getPropertyValue(name).trim() || fallback;
  const theme: ChartTheme = {
    primary: v("--color-chart-1", FALLBACK.primary),
    secondary: v("--color-chart-2", FALLBACK.secondary),
    grid: v("--color-line", FALLBACK.grid),
    axis: v("--color-muted", FALLBACK.axis),
    ink: v("--color-ink", FALLBACK.ink),
    surface: v("--color-surface", FALLBACK.surface),
  };
  cache = { key, theme };
  return theme;
}

function subscribe(onChange: () => void): () => void {
  const media = window.matchMedia?.(DARK_QUERY);
  media?.addEventListener("change", onChange);
  const observer = new MutationObserver(onChange);
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  return () => {
    media?.removeEventListener("change", onChange);
    observer.disconnect();
  };
}

export function useChartTheme(): ChartTheme {
  return useSyncExternalStore(subscribe, read, () => FALLBACK);
}
