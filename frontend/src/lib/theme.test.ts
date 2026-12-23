import { beforeEach, describe, expect, it } from "vitest";

import { applyPreference, parsePreference, readPreference, setPreference, THEME_STORAGE_KEY } from "./theme";

describe("theme", () => {
  beforeEach(() => {
    localStorage.clear();
    delete document.documentElement.dataset.theme;
  });

  it("falls back to the system theme for unknown values", () => {
    expect(parsePreference("dark")).toBe("dark");
    expect(parsePreference("sepia")).toBe("system");
    expect(parsePreference(null)).toBe("system");
  });

  it("stores an explicit choice and puts it on <html>", () => {
    setPreference("dark");
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe("dark");
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(readPreference()).toBe("dark");
  });

  it("removes both when going back to the system theme", () => {
    setPreference("light");
    setPreference("system");
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBeNull();
    expect(document.documentElement.dataset.theme).toBeUndefined();
  });

  it("applies a preference to any root element", () => {
    const el = document.createElement("div");
    applyPreference("light", el);
    expect(el.dataset.theme).toBe("light");
  });
});
