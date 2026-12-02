import { describe, expect, it } from "vitest";

import { lookNote } from "./lookNote";

const pieces = [{ name: "Ivory silk blouse" }, { name: "Navy trousers" }];

describe("lookNote", () => {
  it("uses the generated reason when Adèle explained the look", () => {
    expect(
      lookNote({
        description: "The ivory blouse keeps the navy trousers from reading too severe.",
        occasion: "work",
        clothing_items: pieces,
      }),
    ).toBe("The ivory blouse keeps the navy trousers from reading too severe.");
  });

  it("replaces the generic fallback with a sentence that names the pieces and occasion", () => {
    expect(
      lookNote({
        description: "Chosen from your wardrobe for this occasion.",
        occasion: "casual",
        clothing_items: pieces,
      }),
    ).toBe(
      "The Ivory silk blouse and Navy trousers work for Casual because they share one level of formality and the colours sit in the same register.",
    );
  });
});
