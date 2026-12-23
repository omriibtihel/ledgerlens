/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** URL de l'API LedgerLens, par défaut http://127.0.0.1:8000. */
  readonly VITE_API_URL?: string;
  /** "true" : mode démo hors ligne, sur des réponses enregistrées. */
  readonly VITE_DEMO?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
