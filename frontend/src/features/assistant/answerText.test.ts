// @vitest-environment node
import { describe, expect, it } from "vitest";

import { answerLength, parseAnswer, parseInline, referencedNumbers, stripUngroundedNote, truncateAnswer } from "./answerText";

describe("parseInline", () => {
  it("turns [n] into references and keeps the surrounding text", () => {
    expect(parseInline("Résultat : 296 DT [1], marge 20,3 % [2].")).toEqual([
      { type: "text", text: "Résultat : 296 DT " },
      { type: "ref", ref: 1 },
      { type: "text", text: ", marge 20,3 % " },
      { type: "ref", ref: 2 },
      { type: "text", text: "." },
    ]);
  });

  it("accepts the fullwidth brackets some models use", () => {
    expect(parseInline("296 DT【1】.")).toEqual([
      { type: "text", text: "296 DT" },
      { type: "ref", ref: 1 },
      { type: "text", text: "." },
    ]);
  });

  it("splits grouped references", () => {
    expect(parseInline("[1, 3]")).toEqual([
      { type: "ref", ref: 1 },
      { type: "ref", ref: 3 },
    ]);
  });

  it("reads bold and italic, including a reference inside bold", () => {
    expect(parseInline("**ALPHA [1]** et *note*")).toEqual([
      {
        type: "strong",
        children: [
          { type: "text", text: "ALPHA " },
          { type: "ref", ref: 1 },
        ],
      },
      { type: "text", text: " et " },
      { type: "em", children: [{ type: "text", text: "note" }] },
    ]);
  });

  it("leaves arithmetic stars and identifiers alone", () => {
    expect(parseInline("2 * 3 * 4 et resultat_net_groupe")).toEqual([
      { type: "text", text: "2 * 3 * 4 et resultat_net_groupe" },
    ]);
  });
});

describe("parseAnswer", () => {
  it("parses the answer streamed by the agent", () => {
    const text =
      "Le résultat net de **ALPHA** pour l’exercice 2024 est de **296 441 388 DT** [1].  \nSa marge nette s’élève à **20,3 %** [1].";
    const [block] = parseAnswer(text);
    expect(block?.type).toBe("paragraph");
    expect(block && block.type === "paragraph" && block.children.filter((c) => c.type === "break")).toHaveLength(1);
  });

  it("builds bullet and numbered lists", () => {
    const blocks = parseAnswer("Chiffres :\n- revenus [1]\n- résultat [2]\n\n1. premier\n2. second");
    expect(blocks.map((b) => b.type)).toEqual(["paragraph", "list", "list"]);
    expect(blocks[1]).toMatchObject({ type: "list", ordered: false });
    expect(blocks[2]).toMatchObject({ type: "list", ordered: true });
    expect(referencedNumbers(blocks)).toEqual([1, 2]);
  });
});

describe("stripUngroundedNote", () => {
  it("removes the note appended by the agent", () => {
    const text =
      "Revenus : 12 DT.\n\nAttention : certains nombres de cette réponse ne figurent pas dans les données consultées (12). Vérifiez-les dans les documents sources.";
    expect(stripUngroundedNote(text)).toBe("Revenus : 12 DT.");
  });

  it("keeps any other text", () => {
    expect(stripUngroundedNote("Attention : chiffres provisoires.")).toBe("Attention : chiffres provisoires.");
  });
});

describe("truncateAnswer", () => {
  it("cuts the answer at a character budget and keeps its structure", () => {
    const blocks = parseAnswer("Résultat **296 DT** [1].\n\n- revenus");
    expect(answerLength(blocks)).toBe("Résultat 296 DT ".length + 1 + 1 + "revenus".length);
    expect(truncateAnswer(blocks, 12)).toEqual([
      {
        type: "paragraph",
        children: [
          { type: "text", text: "Résultat " },
          { type: "strong", children: [{ type: "text", text: "296" }] },
        ],
      },
    ]);
    expect(truncateAnswer(blocks, answerLength(blocks))).toEqual(blocks);
  });
});
