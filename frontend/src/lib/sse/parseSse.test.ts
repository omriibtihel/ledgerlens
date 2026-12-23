// @vitest-environment node
import { describe, expect, it } from "vitest";

import { readSse, SseParser, type SseMessage } from "./parseSse";

function streamOf(chunks: (string | Uint8Array)[]): ReadableStream<Uint8Array> {
  const encoder = new TextEncoder();
  return new ReadableStream({
    start(controller) {
      for (const c of chunks) controller.enqueue(typeof c === "string" ? encoder.encode(c) : c);
      controller.close();
    },
  });
}

async function collect(stream: ReadableStream<Uint8Array>): Promise<SseMessage[]> {
  const out: SseMessage[] = [];
  for await (const m of readSse(stream)) out.push(m);
  return out;
}

describe("SseParser", () => {
  it("reads the events sent by /ask/stream", () => {
    const parser = new SseParser();
    const messages = parser.push(
      'event: tool\ndata: {"name": "get_figure"}\n\nevent: answer\ndata: {"answer": "ok"}\n\n',
    );
    expect(messages).toEqual([
      { event: "tool", data: '{"name": "get_figure"}' },
      { event: "answer", data: '{"answer": "ok"}' },
    ]);
  });

  it("waits for the blank line before dispatching, whatever the chunk boundaries", () => {
    const parser = new SseParser();
    expect(parser.push("event: to")).toEqual([]);
    expect(parser.push("ol\ndata: {}")).toEqual([]);
    expect(parser.push("\n")).toEqual([]);
    expect(parser.push("\n")).toEqual([{ event: "tool", data: "{}" }]);
  });

  it("accepts CRLF and CR line endings, even when CRLF is split across chunks", () => {
    const parser = new SseParser();
    expect(parser.push("data: a\r")).toEqual([]);
    // « \r » + « \n » forment un seul CRLF ; le « \r » suivant est la ligne vide qui envoie l'événement.
    expect(parser.push("\n\r")).toEqual([{ event: "message", data: "a" }]);
    // Le « \n » de tête complète le CR précédent : il ne crée pas de ligne vide en trop.
    expect(parser.push("\ndata: b\r\r")).toEqual([{ event: "message", data: "b" }]);
  });

  it("joins multi-line data, ignores comments and unknown fields", () => {
    const parser = new SseParser();
    const messages = parser.push(": keep-alive\nretry: 1000\nfoo: bar\ndata: line 1\ndata:line 2\nid: 7\n\n");
    expect(messages).toEqual([{ event: "message", data: "line 1\nline 2", id: "7" }]);
  });

  it("does not dispatch an event without data and resets the type afterwards", () => {
    const parser = new SseParser();
    expect(parser.push("event: tool\n\ndata: x\n\n")).toEqual([{ event: "message", data: "x" }]);
  });
});

describe("readSse", () => {
  it("decodes UTF-8 characters split across network chunks", async () => {
    const bytes = new TextEncoder().encode('event: answer\ndata: {"answer": "résultat net"}\n\n');
    const cut = bytes.indexOf(0xc3) + 1; // au milieu du « é » (0xC3 0xA9)
    const messages = await collect(streamOf([bytes.slice(0, cut), bytes.slice(cut)]));
    expect(messages).toEqual([{ event: "answer", data: '{"answer": "résultat net"}' }]);
  });

  it("drops an unfinished event at the end of the stream", async () => {
    expect(await collect(streamOf(["data: complete\n\n", "data: cut off"]))).toEqual([
      { event: "message", data: "complete" },
    ]);
  });

  it("cancels the underlying stream when the consumer stops early", async () => {
    let cancelled = false;
    const stream = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(new TextEncoder().encode("data: 1\n\ndata: 2\n\n"));
      },
      cancel() {
        cancelled = true;
      },
    });
    for await (const message of readSse(stream)) {
      expect(message.data).toBe("1");
      break;
    }
    expect(cancelled).toBe(true);
  });
});
