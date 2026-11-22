import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { OutfitRecommendationCard } from "./OutfitRecommendationCard";
import { OutfitService } from "../../services/outfitService";
import { RecommendationService } from "../../services/recommendationService";
import type { GeneratedOutfitRecommendation } from "../../types/stylistResponse";

vi.mock("../../services/outfitService", () => ({
  OutfitService: { saveGeneratedOutfit: vi.fn() },
}));
vi.mock("../../services/recommendationService", () => ({
  RecommendationService: { sendFeedback: vi.fn() },
}));

afterEach(cleanup);

const outfit: GeneratedOutfitRecommendation = {
  item_ids: ["item-1"],
  name: "Brunch look",
  occasion: "Brunch",
  reasoning_summary: "Soft neutrals balance the bold jacket.",
  items: [{ id: "item-1", name: "Linen shirt", image_path: null }],
};

describe("OutfitRecommendationCard", () => {
  it("saves the outfit and shows a saved state", async () => {
    vi.mocked(OutfitService.saveGeneratedOutfit).mockResolvedValue({ id: "outfit-1" } as never);
    const onRefine = vi.fn();
    render(<OutfitRecommendationCard conversationId="conv-1" onRefine={onRefine} outfit={outfit} />);

    fireEvent.click(screen.getByRole("button", { name: /Save outfit/i }));

    await waitFor(() => expect(screen.getByRole("button", { name: /Saved/i })).toBeTruthy());
    expect(OutfitService.saveGeneratedOutfit).toHaveBeenCalledWith(outfit, "conv-1");
  });

  it("shows an inline error and stays retryable when saving fails", async () => {
    vi.mocked(OutfitService.saveGeneratedOutfit).mockRejectedValue(new Error("Save failed."));
    render(<OutfitRecommendationCard conversationId="conv-1" onRefine={vi.fn()} outfit={outfit} />);

    fireEvent.click(screen.getByRole("button", { name: /Save outfit/i }));

    expect(await screen.findByText("Save failed.")).toBeTruthy();
    expect(screen.getByRole("button", { name: /Save outfit/i })).toBeTruthy();
  });

  it("sends like/dislike feedback with the outfit's item ids", async () => {
    vi.mocked(RecommendationService.sendFeedback).mockResolvedValue(undefined);
    render(<OutfitRecommendationCard conversationId="conv-1" onRefine={vi.fn()} outfit={outfit} />);

    fireEvent.click(screen.getByRole("button", { name: /Like/i }));

    await waitFor(() =>
      expect(RecommendationService.sendFeedback).toHaveBeenCalledWith({
        rating: "up",
        conversationId: "conv-1",
        itemIds: ["item-1"],
      }),
    );
  });

  it("calls onRefine with a canned prompt when asking for another suggestion", () => {
    const onRefine = vi.fn();
    render(<OutfitRecommendationCard conversationId="conv-1" onRefine={onRefine} outfit={outfit} />);

    fireEvent.click(screen.getByRole("button", { name: /Suggest another/i }));

    expect(onRefine).toHaveBeenCalledWith("Suggest another outfit for me.");
  });
});
