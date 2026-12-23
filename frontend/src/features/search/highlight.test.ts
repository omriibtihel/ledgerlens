// @vitest-environment node
import { describe, expect, it } from "vitest";

import { highlight } from "./highlight";

describe("highlight", () => {
  it("marks query terms regardless of accents and case", () => {
    expect(highlight("Résultat de l'exercice", "resultat")).toEqual([
      { text: "Résultat", hit: true },
      { text: " de l'exercice", hit: false },
    ]);
  });

  it("ignores short words and returns the snippet untouched without terms", () => {
    expect(highlight("Le PNB", "le")).toEqual([{ text: "Le PNB", hit: false }]);
  });
});
