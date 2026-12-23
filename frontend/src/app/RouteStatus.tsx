import { isRouteErrorResponse, Link, useRouteError } from "react-router";

import { EmptyState } from "../components/ui/primitives";

export function NotFound() {
  return (
    <EmptyState title="Page introuvable">
      <Link to="/" className="text-accent hover:underline">
        Revenir à l'assistant
      </Link>
    </EmptyState>
  );
}

export function RouteError() {
  const error = useRouteError();
  const message = isRouteErrorResponse(error)
    ? `${error.status} ${error.statusText}`
    : error instanceof Error
      ? error.message
      : "Erreur inattendue.";
  return (
    <div className="mx-auto max-w-xl px-6 py-20">
      <EmptyState title="Cet écran a rencontré une erreur">
        <p>{message}</p>
        <Link to="/" className="mt-3 inline-block text-accent hover:underline">
          Revenir à l'assistant
        </Link>
      </EmptyState>
    </div>
  );
}
