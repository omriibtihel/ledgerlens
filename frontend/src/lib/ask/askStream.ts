import { API_URL } from "../../config";
import { errorFromResponse, networkError } from "../api/client";
import type { AskAnswer, AskRequest, ToolCall } from "../api/types";
import { readSse } from "../sse/parseSse";

/** Événements de POST /ask/stream, typés (voir create_app.ask_stream dans app.py). */
export type AskStreamEvent =
  | { type: "tool"; call: ToolCall }
  | { type: "answer"; answer: AskAnswer }
  | { type: "error"; detail: string };

export interface AskStreamOptions {
  signal?: AbortSignal;
  baseUrl?: string;
  /** Injectable pour les tests. */
  fetch?: typeof fetch;
}

/** Le flux s'est fermé sans réponse ni erreur (serveur arrêté, proxy...). */
export class StreamInterruptedError extends Error {
  constructor() {
    super("La connexion à l'assistant s'est interrompue avant la réponse.");
    this.name = "StreamInterruptedError";
  }
}

function toEvent(event: string, data: string): AskStreamEvent | null {
  let payload: unknown;
  try {
    payload = JSON.parse(data);
  } catch {
    return null;
  }
  if (!payload || typeof payload !== "object") return null;
  const p = payload as Record<string, unknown>;
  switch (event) {
    case "tool":
      return typeof p.name === "string"
        ? {
            type: "tool",
            call: { name: p.name, arguments: p.arguments && typeof p.arguments === "object" ? (p.arguments as Record<string, unknown>) : {} },
          }
        : null;
    case "answer":
      return {
        type: "answer",
        answer: {
          answer: typeof p.answer === "string" ? p.answer : "",
          refused: p.refused === true,
          citations: Array.isArray(p.citations) ? (p.citations as AskAnswer["citations"]) : [],
          ungrounded: Array.isArray(p.ungrounded) ? p.ungrounded.map(String) : [],
        },
      };
    case "error":
      return { type: "error", detail: typeof p.detail === "string" ? p.detail : "Erreur inconnue de l'assistant." };
    default:
      return null; // type d'événement inconnu : ignoré, pour rester compatible avec un serveur plus récent
  }
}

/**
 * Pose une question à l'agent et renvoie ses événements au fil de l'eau :
 * zéro ou plusieurs « tool », puis exactement un « answer » ou un « error ».
 *
 * Lève ApiError si la requête est refusée (422...) ou si l'API est injoignable,
 * StreamInterruptedError si le flux se ferme trop tôt, et l'AbortError de fetch
 * si `signal` est annulé.
 */
export async function* askStream(
  request: AskRequest,
  { signal, baseUrl = API_URL, fetch: fetchImpl = globalThis.fetch }: AskStreamOptions = {},
): AsyncGenerator<AskStreamEvent, void, undefined> {
  let response: Response;
  try {
    response = await fetchImpl(`${baseUrl}/ask/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
      body: JSON.stringify({ question: request.question, history: request.history ?? [] }),
      signal,
    });
  } catch (cause) {
    if (signal?.aborted) throw cause;
    throw networkError(cause);
  }
  if (!response.ok) throw await errorFromResponse(response);
  if (!response.body) throw new StreamInterruptedError();

  for await (const message of readSse(response.body)) {
    const event = toEvent(message.event, message.data);
    if (!event) continue;
    yield event;
    if (event.type !== "tool") return; // réponse ou erreur : le flux est terminé
  }
  if (signal?.aborted) throw signal.reason;
  throw new StreamInterruptedError();
}
