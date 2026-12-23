// @vitest-environment node
import { describe, expect, it } from "vitest";

import type { Citation } from "../../lib/api/types";
import { answerToPlainText } from "./copyText";

const citation: Citation = {
  ref: 1,
  company_code: "ALPHA",
  fiscal_year: 2024,
  basis: "consolidated",
  document: "alpha-2024.pdf",
  url: "demo://alpha-2024.pdf",
  page: 2,
  label: "Résultat net de l'ensemble consolidé",
  printed: "296 441 388",
  scale: 1,
  method: "text",
  is_comparative: false,
};

describe("answerToPlainText", () => {
  it("drops Markdown, keeps references and lists the sources", () => {
    expect(
      answerToPlainText({
        answer: "Le résultat net de **ALPHA** est de **296 441 388 DT** [1].  \nSa marge est de *20,3 %*.",
        refused: false,
        citations: [citation],
        ungrounded: [],
      }),
    ).toBe(
      "Le résultat net de ALPHA est de 296 441 388 DT [1].\nSa marge est de 20,3 %.\n\n" +
        "Sources :\n[1] alpha-2024.pdf, p. 2 (Résultat net de l'ensemble consolidé)",
    );
  });

  it("returns the text alone when there is no source", () => {
    expect(answerToPlainText({ answer: "Refus.", refused: true, citations: [], ungrounded: [] })).toBe("Refus.");
  });
});
