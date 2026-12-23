// @vitest-environment node
import { describe, expect, it, vi } from "vitest";

import { ApiError } from "../api/client";
import { askStream, StreamInterruptedError, type AskStreamEvent } from "./askStream";

const ANSWER = {
  answer: "Le résultat net de **ALPHA** est de **296 441 388 DT** [1].",
  refused: false,
  citations: [
    {
      ref: 1,
      company_code: "ALPHA",
      fiscal_year: 2024,
      basis: "consolidated",
      document: "alpha-2024.pdf",
      url: "https://example.org/alpha-2024.pdf",
      page: 2,
      label: "Résultat net de l'ensemble consolidé",
      printed: "296 441 388",
      scale: 1,
      method: "text",
      is_comparative: false,
    },
  ],
  ungrounded: [],
};

function sse(...events: [string, unknown][]): string {
  return events.map(([kind, data]) => `event: ${kind}\ndata: ${JSON.stringify(data)}\n\n`).join("");
}

function fakeFetch(body: string | null, init: ResponseInit = { status: 200 }) {
  return vi.fn<typeof fetch>(async () => new Response(body, { headers: { "Content-Type": "text/event-stream" }, ...init }));
}

async function collect(gen: AsyncGenerator<AskStreamEvent>): Promise<AskStreamEvent[]> {
  const out: AskStreamEvent[] = [];
  for await (const e of gen) out.push(e);
  return out;
}

describe("askStream", () => {
  it("posts the question and history, then yields tool steps and the answer", async () => {
    const fetchMock = fakeFetch(
      sse(
        ["tool", { name: "get_figure", arguments: { company: "ALPHA", item: "resultat_net", year: 2024 } }],
        ["answer", ANSWER],
      ),
    );
    const history = [
      { role: "user" as const, content: "Bonjour" },
      { role: "assistant" as const, content: "Bonjour !" },
    ];
    const events = await collect(
      askStream({ question: "Résultat net d'ALPHA ?", history }, { fetch: fetchMock, baseUrl: "http://api" }),
    );

    expect(events).toEqual([
      { type: "tool", call: { name: "get_figure", arguments: { company: "ALPHA", item: "resultat_net", year: 2024 } } },
      { type: "answer", answer: ANSWER },
    ]);
    const [url, init] = fetchMock.mock.calls[0]!;
    expect(url).toBe("http://api/ask/stream");
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toEqual({ question: "Résultat net d'ALPHA ?", history });
  });

  it("yields the server-side error event", async () => {
    const events = await collect(askStream({ question: "x?" }, { fetch: fakeFetch(sse(["error", { detail: "clé API manquante" }])) }));
    expect(events).toEqual([{ type: "error", detail: "clé API manquante" }]);
  });

  it("ignores unknown events and malformed data", async () => {
    const body = "event: ping\ndata: {}\n\nevent: tool\ndata: not json\n\n" + sse(["answer", ANSWER]);
    const events = await collect(askStream({ question: "x?" }, { fetch: fakeFetch(body) }));
    expect(events.map((e) => e.type)).toEqual(["answer"]);
  });

  it("raises an ApiError with FastAPI's validation message", async () => {
    const fetchMock = fakeFetch(JSON.stringify({ detail: [{ msg: "String should have at least 2 characters" }] }), {
      status: 422,
    });
    await expect(collect(askStream({ question: "x" }, { fetch: fetchMock }))).rejects.toMatchObject({
      status: 422,
      detail: "String should have at least 2 characters",
    });
  });

  it("raises a network ApiError when the API is unreachable", async () => {
    const fetchMock = vi.fn<typeof fetch>(async () => {
      throw new TypeError("Failed to fetch");
    });
    const error = await collect(askStream({ question: "x?" }, { fetch: fetchMock })).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).isNetwork).toBe(true);
  });

  it("raises StreamInterruptedError when the stream closes before the answer", async () => {
    const body = sse(["tool", { name: "list_companies", arguments: {} }]);
    await expect(collect(askStream({ question: "x?" }, { fetch: fakeFetch(body) }))).rejects.toBeInstanceOf(
      StreamInterruptedError,
    );
  });

  it("stops when the caller aborts", async () => {
    const controller = new AbortController();
    const fetchMock = vi.fn<typeof fetch>(async (_url, init) => {
      const signal = init?.signal;
      return new Response(
        new ReadableStream<Uint8Array>({
          start(c) {
            c.enqueue(new TextEncoder().encode(sse(["tool", { name: "list_companies", arguments: {} }])));
            signal?.addEventListener("abort", () => c.error(signal.reason));
          },
        }),
      );
    });
    const seen: string[] = [];
    const run = (async () => {
      for await (const e of askStream({ question: "x?" }, { fetch: fetchMock, signal: controller.signal })) {
        seen.push(e.type);
        controller.abort();
      }
    })();
    await expect(run).rejects.toMatchObject({ name: "AbortError" });
    expect(seen).toEqual(["tool"]);
  });
});
