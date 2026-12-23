// @vitest-environment node
import { describe, expect, it } from "vitest";

import type { ConversationState } from "./conversation";
import { deserialize, serialize } from "./persistence";

const state: ConversationState = {
  turns: [
    { id: "u1", role: "user", text: "Résultat net d'ALPHA ?" },
    {
      id: "a1",
      role: "assistant",
      status: "done",
      steps: [{ name: "get_figure", arguments: {} }],
      answer: { answer: "296 DT [1]", refused: false, citations: [], ungrounded: [] },
    },
    { id: "u2", role: "user", text: "Et BEX ?" },
    { id: "a2", role: "assistant", status: "streaming", steps: [] },
  ],
};

describe("conversation persistence", () => {
  it("round-trips a conversation and marks an unfinished answer as interrupted", () => {
    const restored = deserialize(serialize(state));
    expect(restored.turns).toHaveLength(4);
    expect(restored.turns[1]).toEqual(state.turns[1]);
    expect(restored.turns[3]).toMatchObject({ id: "a2", status: "cancelled" });
  });

  it("ignores invalid or foreign data", () => {
    expect(deserialize(null).turns).toEqual([]);
    expect(deserialize("not json").turns).toEqual([]);
    expect(deserialize(JSON.stringify({ turns: [{ id: 1, role: "user" }] })).turns).toEqual([]);
    expect(deserialize(JSON.stringify({ turns: [{ id: "a", role: "assistant", status: "streaming", steps: [] }] })).turns).toEqual([]);
  });
});
