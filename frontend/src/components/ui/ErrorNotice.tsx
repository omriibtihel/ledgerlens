import { API_URL } from "../../config";
import { ApiError } from "../../lib/api/client";
import { Button } from "./Button";
import { AlertIcon, RefreshIcon } from "./icons";

/** Affiche une erreur d'API en clair, avec la marche à suivre quand l'API est injoignable. */
export function ErrorNotice({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const network = error instanceof ApiError && error.isNetwork;
  const message =
    error instanceof ApiError ? error.detail : error instanceof Error ? error.message : "Erreur inattendue.";
  return (
    <div role="alert" className="flex items-start gap-3 rounded-xl border border-danger/25 bg-danger-soft px-4 py-3 text-sm">
      <AlertIcon className="mt-0.5 size-4 shrink-0 text-danger" />
      <div className="min-w-0 flex-1">
        <p className="font-medium text-ink">{network ? "L'API ne répond pas" : "La requête a échoué"}</p>
        <p className="mt-0.5 text-ink-soft">{message}</p>
        {network && (
          <p className="mt-2 text-xs text-muted">
            Lancez l'API puis réessayez :{" "}
            <code className="rounded bg-surface px-1 py-0.5 text-ink">python -m ledgerlens serve</code> (attendue sur{" "}
            {API_URL}).
          </p>
        )}
      </div>
      {onRetry && (
        <Button size="sm" variant="secondary" onClick={onRetry}>
          <RefreshIcon className="size-3.5" />
          Réessayer
        </Button>
      )}
    </div>
  );
}
