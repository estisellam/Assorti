import { describe, expect, it } from "vitest";

import { categorySlugFor } from "./garmentTaxonomy";

describe("categorySlugFor", () => {
  it("routes skirt subtypes to their own category, not Bottoms or Dresses", () => {
    expect(categorySlugFor("bottom", "midi_skirt")).toBe("skirts");
    expect(categorySlugFor("bottom", "mini_skirt")).toBe("skirts");
    expect(categorySlugFor("bottom", "skirt")).toBe("skirts");
  });

  it("keeps non-skirt bottoms under Bottoms", () => {
    expect(categorySlugFor("bottom", "jeans")).toBe("bottoms");
    expect(categorySlugFor("bottom", null)).toBe("bottoms");
  });

  it("routes bags to their own category, not Accessories", () => {
    expect(categorySlugFor("bag", "tote")).toBe("bags");
  });

  it("falls back to null for an unresolved bucket, never a stray free-text value", () => {
    expect(categorySlugFor("", null)).toBeNull();
    expect(categorySlugFor(null, null)).toBeNull();
  });
});
