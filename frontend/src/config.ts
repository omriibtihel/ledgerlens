/**
 * Mode démo (VITE_DEMO=true) : l'interface tourne sans back-end, sur des réponses
 * enregistrées depuis l'API réelle (src/demo). Sert à la démo en ligne.
 */
export const DEMO: boolean = import.meta.env.VITE_DEMO === "true";

/** URL de base de l'API, sans barre oblique finale (VITE_API_URL, sinon l'API locale). */
export const API_URL: string = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");
