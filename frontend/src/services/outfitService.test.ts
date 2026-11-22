import { beforeEach, describe, expect, it, vi } from "vitest";

import { http } from "./http";
import { OutfitService } from "./outfitService";
import type { GeneratedOutfitRecommendation } from "../types/stylistResponse";

vi.mock("./http", () => ({ http: { get: vi.fn(), post: vi.fn(), put: vi.fn(), delete: vi.fn() } }));

const outfit: GeneratedOutfitRecommendation = {
  item_ids: ["item-1", "item-2"],
  name: "Brunch look",
  occasion: "Brunch",
  style_label: "Relaxed",
  dominant_palette: "Earth tones",
  reasoning_summary: "Pairs well together.",
};

describe("OutfitService.saveGeneratedOutfit", () => {
  beforeEach(() => vi.clearAllMocks());

  it("creates the outfit from the generated card, then links each item", async () => {
    vi.mocked(http.post).mockResolvedValueOnce({ data: { id: "outfit-1" } });
    vi.mocked(http.post).mockResolvedValueOnce({ data: { id: "outfit-1" } });
    vi.mocked(http.post).mockResolvedValueOnce({ data: { id: "outfit-1" } });

    const result = await OutfitService.saveGeneratedOutfit(outfit, "conv-1");

    expect(http.post).toHaveBeenNthCalledWith(1, "/outfits", {
      name: "Brunch look",
      description: "Pairs well together.",
      season: null,
      occasion: "Brunch",
      is_favorite: false,
      image_path: null,
      generated_by: "adele",
      source_conversation_id: "conv-1",
      style_label: "Relaxed",
      color_strategy: "Earth tones",
    });
    expect(http.post).toHaveBeenNthCalledWith(2, "/outfits/outfit-1/items", {
      clothing_item_id: "item-1",
    });
    expect(http.post).toHaveBeenNthCalledWith(3, "/outfits/outfit-1/items", {
      clothing_item_id: "item-2",
    });
    expect(result).toEqual({ id: "outfit-1" });
  });

  it("propagates the error when adding an item fails", async () => {
    vi.mocked(http.post).mockResolvedValueOnce({ data: { id: "outfit-1" } });
    vi.mocked(http.post).mockRejectedValueOnce(new Error("Item not found."));

    await expect(OutfitService.saveGeneratedOutfit(outfit, null)).rejects.toThrow(
      "Item not found.",
    );
  });
});
