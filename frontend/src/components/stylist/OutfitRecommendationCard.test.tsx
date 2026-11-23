import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { OutfitRecommendationCard } from "./OutfitRecommendationCard";
import { OutfitService } from "../../services/outfitService";
import { ToastProvider } from "../../contexts/ToastContext";
import type { GeneratedOutfitRecommendation } from "../../types/stylistResponse";

vi.mock("../../services/outfitService", () => ({
  OutfitService: { saveGeneratedOutfit: vi.fn() },
}));

afterEach(cleanup);

const outfit: GeneratedOutfitRecommendation = {
  item_ids: ["item-1"],
  name: "Brunch look",
  occasion: "Brunch",
  reasoning_summary: "Soft neutrals balance the bold jacket.",
  items: [{ id: "item-1", name: "Linen shirt", image_path: null }],
};

function renderCard(onRefine = vi.fn()) {
  render(
    <ToastProvider>
      <OutfitRecommendationCard conversationId="conv-1" onRefine={onRefine} outfit={outfit} />
    </ToastProvider>,
  );
  return onRefine;
}

describe("OutfitRecommendationCard", () => {
  it("saves the outfit and shows a saved state", async () => {
    vi.mocked(OutfitService.saveGeneratedOutfit).mockResolvedValue({ id: "outfit-1" } as never);
    renderCard();

    fireEvent.click(screen.getByRole("button", { name: /Save outfit/i }));

    await waitFor(() => expect(screen.getByRole("button", { name: /Saved/i })).toBeTruthy());
    expect(OutfitService.saveGeneratedOutfit).toHaveBeenCalledWith(outfit, "conv-1");
  });

  it("shows an inline error and stays retryable when saving fails", async () => {
    vi.mocked(OutfitService.saveGeneratedOutfit).mockRejectedValue(new Error("Save failed."));
    renderCard();

    fireEvent.click(screen.getByRole("button", { name: /Save outfit/i }));

    expect(await screen.findByText("Save failed.")).toBeTruthy();
    expect(screen.getByRole("button", { name: /Save outfit/i })).toBeTruthy();
  });

  it("shows a 'coming soon' toast when adding to calendar", async () => {
    renderCard();

    fireEvent.click(screen.getByRole("button", { name: "Add to calendar" }));

    expect(await screen.findByText("Calendar is coming soon.")).toBeTruthy();
  });

  it("calls onRefine with a canned prompt when swapping a piece", () => {
    const onRefine = renderCard();

    fireEvent.click(screen.getByRole("button", { name: "Swap a piece" }));

    expect(onRefine).toHaveBeenCalledWith("Suggest a different piece for this look.");
  });
});
