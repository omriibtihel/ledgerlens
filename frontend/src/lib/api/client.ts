import { API_URL } from "../../config";

/** Erreur d'appel à l'API. `status` vaut 0 quand l'API est injoignable. */
export class ApiError extends Error {
  readonly status: number;
  readonly detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }

  get isNotFound(): boolean {
    return this.status === 404;
  }

  get isNetwork(): boolean {
    return this.status === 0;
  }
}

export type QueryParams = Record<string, string | number | undefined | null>;

export function buildUrl(path: string, params?: QueryParams, base: string = API_URL): string {
  const url = new URL(path.replace(/^\/+/, ""), `${base}/`);
  for (const [key, value] of Object.entries(params ?? {})) {
    if (value !== undefined && value !== null && value !== "") url.searchParams.set(key, String(value));
  }
  return url.toString();
}

/**
 * Message lisible tiré d'une réponse d'erreur FastAPI :
 * `{"detail": "..."}` (erreur métier) ou `{"detail": [{"msg": ...}]}` (validation, 422).
 */
export async function errorFromResponse(response: Response): Promise<ApiError> {
  let detail = `${response.status} ${response.statusText}`.trim();
  try {
    const body: unknown = await response.json();
    if (body && typeof body === "object" && "detail" in body) {
      const d = (body as { detail: unknown }).detail;
      if (typeof d === "string") detail = d;
      else if (Array.isArray(d)) {
        detail = d
          .map((e) => (e && typeof e === "object" && "msg" in e ? String((e as { msg: unknown }).msg) : String(e)))
          .join(" ; ");
      }
    }
  } catch {
    // corps absent ou non JSON : on garde le code HTTP
  }
  return new ApiError(response.status, detail);
}

export function networkError(cause: unknown): ApiError {
  const error = new ApiError(0, `API injoignable à ${API_URL}. Vérifiez qu'elle est lancée.`);
  error.cause = cause;
  return error;
}

export async function apiGet<T>(path: string, params?: QueryParams, signal?: AbortSignal): Promise<T> {
  let response: Response;
  try {
    response = await fetch(buildUrl(path, params), { headers: { Accept: "application/json" }, signal });
  } catch (cause) {
    if (signal?.aborted) throw cause;
    throw networkError(cause);
  }
  if (!response.ok) throw await errorFromResponse(response);
  return (await response.json()) as T;
}
