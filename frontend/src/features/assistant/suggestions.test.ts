// @vitest-environment node
import { describe, expect, it } from "vitest";

import type { Company } from "../../lib/api/types";
import { alternativesAfterRefusal, companyIn, starterQuestions } from "./suggestions";

const companies: Company[] = [
  { code: "ALPHA", name: "Société Alpha Boissons", sector: "Biens de consommation", fiscal_years: [2023, 2024] },
  { code: "BH-L", name: "BH Leasing", sector: "Sociétés financières", fiscal_years: [2024] },
];

describe("suggestions", () => {
  it("builds starter questions from the available companies", () => {
    expect(starterQuestions(companies)[0]).toBe("Quel est le résultat net d'ALPHA en 2024 ?");
    expect(starterQuestions([])).toHaveLength(2);
  });

  it("finds the company named in a question, by code or by name", () => {
    expect(companyIn("Dois-je acheter BH-L ?", companies)?.code).toBe("BH-L");
    expect(companyIn("faut-il vendre société alpha boissons", companies)?.code).toBe("ALPHA");
    expect(companyIn("Quelle action acheter ?", companies)?.code).toBe("ALPHA");
  });

  it("offers factual questions after a refusal", () => {
    expect(alternativesAfterRefusal("Dois-je acheter BH-L ?", companies)).toContain(
      "Quelle est la croissance du résultat net de BH-L en 2024 ?",
    );
  });
});
