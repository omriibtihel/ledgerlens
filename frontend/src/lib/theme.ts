import { useSyncExternalStore } from "react";

/**
 * Choix du thème : « system » suit le réglage du système, « light » et « dark » l'imposent.
 * Le choix est mémorisé et posé sur <html data-theme>. index.html l'applique avant le
 * premier affichage (même clé), pour éviter un flash de la mauvaise couleur.
 */
export type ThemePreference = "system" | "light" | "dark";

export const THEME_STORAGE_KEY = "ledgerlens:theme";
const listeners = new Set<() => void>();

export function parsePreference(value: string | null | undefined): ThemePreference {
  return value === "light" || value === "dark" ? value : "system";
}

export function readPreference(): ThemePreference {
  try {
    return parsePreference(localStorage.getItem(THEME_STORAGE_KEY));
  } catch {
    return "system"; // stockage indisponible (navigation privée stricte)
  }
}

export function applyPreference(pref: ThemePreference, root: HTMLElement = document.documentElement): void {
  if (pref === "system") delete root.dataset.theme;
  else root.dataset.theme = pref;
}

export function setPreference(pref: ThemePreference): void {
  try {
    if (pref === "system") localStorage.removeItem(THEME_STORAGE_KEY);
    else localStorage.setItem(THEME_STORAGE_KEY, pref);
  } catch {
    // le choix reste valable pour cette page
  }
  applyPreference(pref);
  listeners.forEach((l) => l());
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function useThemePreference(): [ThemePreference, (pref: ThemePreference) => void] {
  const pref = useSyncExternalStore(subscribe, readPreference, () => "system" as const);
  return [pref, setPreference];
}
