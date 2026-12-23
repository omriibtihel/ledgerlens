// @vitest-environment node
import { describe, expect, it } from "vitest";

import type { AskAnswer } from "../../lib/api/types";
import { conversationReducer, historyFor, initialConversation, isStreaming, type ConversationState } from "./conversation";

const answer = (text: string): AskAnswer => ({ answer: text, refused: false, citations: [], ungrounded: [] });

function ask(state: ConversationState, n: number, question: string): ConversationState {
  return conversationReducer(state, { type: "ask", userId: `u${n}`, assistantId: `a${n}`, question });
}

describe("conversationReducer", () => {
  it("adds the question and a streaming answer, then the tool steps and the answer", () => {
    let s = ask(initialConversation, 1, "Résultat net d'ALPHA ?");
    expect(isStreaming(s)).toBe(true);
    s = conversationReducer(s, { type: "tool", id: "a1", call: { name: "get_figure", arguments: {} } });
    s = conversationReducer(s, { type: "answer", id: "a1", answer: answer("296 DT [1]") });
    expect(isStreaming(s)).toBe(false);
    expect(s.turns[1]).toMatchObject({ status: "done", steps: [{ name: "get_figure" }], answer: { answer: "296 DT [1]" } });
  });

  it("ignores late events for a turn that is no longer streaming", () => {
    let s = ask(initialConversation, 1, "q?");
    s = conversationReducer(s, { type: "cancel", id: "a1" });
    s = conversationReducer(s, { type: "answer", id: "a1", answer: answer("trop tard") });
    expect(s.turns[1]).toMatchObject({ status: "cancelled" });
    expect(s.turns[1]).not.toHaveProperty("answer");
  });

  it("records errors", () => {
    const s = conversationReducer(ask(initialConversation, 1, "q?"), { type: "error", id: "a1", message: "API injoignable" });
    expect(s.turns[1]).toMatchObject({ status: "error", error: "API injoignable" });
  });
});

describe("historyFor", () => {
  it("keeps only completed exchanges, capped to the API limit", () => {
    let s = initialConversation;
    for (let i = 0; i < 12; i++) {
      s = ask(s, i, `question ${i}`);
      s = conversationReducer(s, { type: "answer", id: `a${i}`, answer: answer(`réponse ${i}`) });
    }
    s = ask(s, 99, "en échec");
    s = conversationReducer(s, { type: "error", id: "a99", message: "x" });

    const history = historyFor(s);
    expect(history).toHaveLength(20);
    expect(history[0]).toEqual({ role: "user", content: "question 2" });
    expect(history.at(-1)).toEqual({ role: "assistant", content: "réponse 11" });
  });
});
