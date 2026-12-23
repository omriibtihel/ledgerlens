// @vitest-environment node
import { describe, expect, it } from "vitest";

import { de, formatDt, formatDtCompact, formatPercent, pdfPageUrl, scaleLabel, variation } from "./format";

describe("format", () => {
  it("formats dinars like the back-end", () => {
    expect(formatDt(1396203653)).toBe("1 396 203 653 DT");
    expect(formatDt(-380200)).toBe("-380 200 DT");
    expect(formatDt(0)).toBe("0 DT");
  });

  it("abbreviates amounts for chart axes", () => {
    expect(formatDtCompact(1_396_203_653)).toBe("1,4 Md");
    expect(formatDtCompact(296_441_388)).toBe("296,4 M");
    expect(formatDtCompact(950)).toBe("950");
  });

  it("formats percentages and variations", () => {
    expect(formatPercent(0.2026578833195475)).toBe("20,3 %");
    expect(variation(110, 100)).toBeCloseTo(0.1);
    expect(variation(5, -10)).toBeCloseTo(1.5); // même convention que les ratios de croissance
    expect(variation(5, 0)).toBeNull();
  });

  it("links to the PDF page only for web URLs", () => {
    expect(pdfPageUrl("https://www.bvmt.com.tn/a.pdf", 12)).toBe("https://www.bvmt.com.tn/a.pdf#page=12");
    expect(pdfPageUrl("https://x.org/a.pdf#zoom=50", 3)).toBe("https://x.org/a.pdf#page=3");
    expect(pdfPageUrl("demo://alpha.pdf", 2)).toBeNull();
  });

  it("describes scales and elides French prepositions", () => {
    expect(scaleLabel(1000)).toBe("en milliers de dinars");
    expect(de("ALPHA")).toBe("d'ALPHA");
    expect(de("BEX")).toBe("de BEX");
  });
});
