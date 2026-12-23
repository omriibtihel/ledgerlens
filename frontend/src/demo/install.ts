import { API_URL } from "../config";
import type { DemoFixtures } from "./catalog";
import { createDemoFetch } from "./demoFetch";

/**
 * Active la démo hors ligne : les appels à l'API sont servis par les enregistrements.
 * Chargé seulement si VITE_DEMO=true (import dynamique dans main.tsx) : le paquet
 * normal ne contient ni ce code ni les données enregistrées.
 */
export async function installDemo(): Promise<void> {
  const fixtures = (await import("./fixtures.json")).default as DemoFixtures;
  const realFetch = globalThis.fetch.bind(globalThis);
  globalThis.fetch = createDemoFetch(fixtures, { apiUrl: API_URL, fallback: realFetch });
}
