// @vitest-environment node
import { describe, expect, it } from "vitest";

import { niceScale } from "./niceScale";

describe("niceScale", () => {
  it("uses round steps for ratios", () => {
    expect(niceScale([0.2118, 0.09])).toEqual({ domain: [0, 0.3], ticks: [0, 0.1, 0.2, 0.3] });
  });

  it("uses round steps for amounts in dinars", () => {
    expect(niceScale([2_122_262_765, 9_387_000_000]).ticks).toEqual([0, 2.5e9, 5e9, 7.5e9, 1e10]);
  });

  it("keeps zero and covers losses", () => {
    expect(niceScale([-50, 120])).toEqual({ domain: [-50, 150], ticks: [-50, 0, 50, 100, 150] });
  });

  it("handles empty or flat data", () => {
    expect(niceScale([])).toEqual({ domain: [0, 1], ticks: [0, 1] });
    expect(niceScale([0, 0])).toEqual({ domain: [0, 1], ticks: [0, 1] });
  });
});
