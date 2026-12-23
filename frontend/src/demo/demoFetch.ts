import { questionKey, requestKey, type DemoFixtures, type RecordedEvent } from "./catalog";

/**
 * Remplaçant de `fetch` pour la démo hors ligne : il rejoue les réponses enregistrées
 * depuis l'API réelle. Le reste de l'application (client, lecteur SSE, composants)
 * fonctionne exactement comme avec le back-end.
 */

export const UNKNOWN_QUESTION_ANSWER =
  "Cette démo en ligne rejoue des réponses enregistrées depuis l'API réelle : elle ne peut pas répondre à une nouvelle question. " +
  "Essayez l'une des questions proposées, ou lancez le projet en local (voir le README) pour interroger l'agent librement.";

export interface DemoFetchOptions {
  /** Origine de l'API à intercepter (API_URL). */
  apiUrl: string;
  /** Multiplie les délais enregistrés entre événements (0 dans les tests). */
  delayScale?: number;
  /** Plafond d'un délai rejoué, en millisecondes. */
  maxDelayMs?: number;
  /** fetch réel, pour toute URL hors de l'API (ressources statiques...). */
  fallback?: typeof fetch;
}

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

function sseStream(events: RecordedEvent[], scale: number, maxDelay: number, signal?: AbortSignal | null) {
  const encoder = new TextEncoder();
  let timer: ReturnType<typeof setTimeout> | undefined;
  return new ReadableStream<Uint8Array>({
    start(controller) {
      let i = 0;
      const onAbort = () => {
        clearTimeout(timer);
        controller.error(signal?.reason ?? new DOMException("Aborted", "AbortError"));
      };
      if (signal?.aborted) return onAbort();
      signal?.addEventListener("abort", onAbort, { once: true });
      const next = () => {
        const e = events[i++];
        if (!e) {
          signal?.removeEventListener("abort", onAbort);
          controller.close();
          return;
        }
        timer = setTimeout(
          () => {
            controller.enqueue(encoder.encode(`event: ${e.event}\ndata: ${JSON.stringify(e.data)}\n\n`));
            next();
          },
          Math.min(maxDelay, e.delayMs) * scale,
        );
      };
      next();
    },
    cancel() {
      clearTimeout(timer);
    },
  });
}

export function createDemoFetch(fixtures: DemoFixtures, options: DemoFetchOptions): typeof fetch {
  const { apiUrl, delayScale = 1, maxDelayMs = 1800, fallback } = options;
  const api = new URL(`${apiUrl.replace(/\/+$/, "")}/`);
  const conversations = new Map(fixtures.ask.map((c) => [questionKey(c.question), c]));

  return async (input, init) => {
    const request = new Request(input, init);
    const url = new URL(request.url);
    if (url.origin !== api.origin || !url.pathname.startsWith(api.pathname)) {
      if (fallback) return fallback(input, init);
      throw new TypeError(`URL hors de l'API en mode démo : ${url.href}`);
    }
    const path = `/${url.pathname.slice(api.pathname.length)}`;

    if (request.method === "POST" && path === "/ask/stream") {
      const body = (await request.json().catch(() => ({}))) as { question?: unknown };
      const question = typeof body.question === "string" ? body.question : "";
      if (question.trim().length < 2) {
        return json({ detail: [{ msg: "String should have at least 2 characters" }] }, 422);
      }
      const recorded = conversations.get(questionKey(question));
      const events: RecordedEvent[] = recorded?.events ?? [
        {
          event: "answer",
          data: { answer: UNKNOWN_QUESTION_ANSWER, refused: false, citations: [], ungrounded: [] },
          delayMs: 600,
        },
      ];
      return new Response(sseStream(events, delayScale, maxDelayMs, init?.signal ?? request.signal), {
        headers: { "Content-Type": "text/event-stream" },
      });
    }

    if (request.method !== "GET") return json({ detail: "Méthode non disponible dans la démo." }, 405);
    const hit = fixtures.get[requestKey(path, url.searchParams)];
    if (hit) return json(hit.body, hit.status);
    // Recherche non enregistrée : aucun résultat, comme une recherche sans correspondance.
    if (path === "/search") return json([]);
    return json({ detail: "Donnée non disponible dans la démo hors ligne." }, 404);
  };
}
