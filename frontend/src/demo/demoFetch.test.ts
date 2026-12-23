// @vitest-environment node
import { describe, expect, it, vi } from "vitest";

import { askStream } from "../lib/ask/askStream";
import { questionKey, requestKey, type DemoFixtures } from "./catalog";
import { createDemoFetch, UNKNOWN_QUESTION_ANSWER } from "./demoFetch";

const API = "http://127.0.0.1:8000";

const fixtures: DemoFixtures = {
  recordedAt: "2026-12-23T00:00:00.000Z",
  get: {
    "/companies": { status: 200, body: [{ code: "ALPHA" }] },
    [requestKey("/companies/ALPHA/figures/pnb", { year: 2024, basis: "auto" })]: {
      status: 404,
      body: { detail: "pas de PNB" },
    },
    [requestKey("/search", { q: "résultat", k: 8 })]: { status: 200, body: [{ page: 2 }] },
  },
  ask: [
    {
      question: "Quel est le résultat net d'ALPHA en 2024 ?",
      events: [
        { event: "tool", data: { name: "get_figure", arguments: { company: "ALPHA" } }, delayMs: 900 },
        { event: "answer", data: { answer: "296 DT [1]", refused: false, citations: [], ungrounded: [] }, delayMs: 1200 },
      ],
    },
  ],
};

const demoFetch = createDemoFetch(fixtures, { apiUrl: API, delayScale: 0 });

describe("requestKey and questionKey", () => {
  it("sorts parameters so that the key does not depend on their order", () => {
    expect(requestKey("/compare", new URLSearchParams("year=2024&companies=BEX,ALPHA&metric=x"))).toBe(
      "/compare?companies=BEX%2CALPHA&metric=x&year=2024",
    );
    expect(requestKey("/health", {})).toBe("/health");
  });

  it("matches questions regardless of case, spacing and final punctuation", () => {
    expect(questionKey("  Quel est le résultat net d’ALPHA en 2024 ?  ")).toBe(questionKey("quel est le résultat  net d'alpha en 2024"));
  });
});

describe("createDemoFetch", () => {
  it("replays recorded GET responses, with their status", async () => {
    expect(await (await demoFetch(`${API}/companies`)).json()).toEqual([{ code: "ALPHA" }]);
    const notFound = await demoFetch(`${API}/companies/ALPHA/figures/pnb?basis=auto&year=2024`);
    expect(notFound.status).toBe(404);
  });

  it("returns no result for a search that was not recorded, and 404 otherwise", async () => {
    expect(await (await demoFetch(`${API}/search?q=${encodeURIComponent("résultat")}&k=8`)).json()).toEqual([{ page: 2 }]);
    expect(await (await demoFetch(`${API}/search?q=inconnu&k=8`)).json()).toEqual([]);
    expect((await demoFetch(`${API}/metrics`)).status).toBe(404);
  });

  it("streams a recorded conversation through the real SSE reader", async () => {
    const events = [];
    for await (const e of askStream({ question: "quel est le résultat net d'ALPHA en 2024" }, { baseUrl: API, fetch: demoFetch })) {
      events.push(e.type);
    }
    expect(events).toEqual(["tool", "answer"]);
  });

  it("explains the demo limits for a question that was not recorded", async () => {
    const events = [];
    for await (const e of askStream({ question: "Une autre question ?" }, { baseUrl: API, fetch: demoFetch })) events.push(e);
    expect(events).toEqual([
      { type: "answer", answer: { answer: UNKNOWN_QUESTION_ANSWER, refused: false, citations: [], ungrounded: [] } },
    ]);
  });

  it("validates the question like the API", async () => {
    const response = await demoFetch(`${API}/ask/stream`, { method: "POST", body: JSON.stringify({ question: "x" }) });
    expect(response.status).toBe(422);
  });

  it("stops the replay when the caller aborts", async () => {
    const slow = createDemoFetch(fixtures, { apiUrl: API, delayScale: 1 });
    const controller = new AbortController();
    const run = (async () => {
      for await (const e of askStream({ question: "Quel est le résultat net d'ALPHA en 2024 ?" }, { baseUrl: API, fetch: slow, signal: controller.signal })) {
        void e;
      }
    })();
    setTimeout(() => controller.abort(), 10);
    await expect(run).rejects.toMatchObject({ name: "AbortError" });
  });

  it("passes other URLs to the real fetch", async () => {
    const fallback = vi.fn<typeof fetch>(async () => new Response("ok"));
    const f = createDemoFetch(fixtures, { apiUrl: API, fallback });
    await f("http://localhost:5173/favicon.svg");
    expect(fallback).toHaveBeenCalledOnce();
  });
});
