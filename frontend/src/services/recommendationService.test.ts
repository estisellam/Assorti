import { beforeEach, describe, expect, it, vi } from "vitest";

import { http } from "./http";
import { RecommendationService } from "./recommendationService";

vi.mock("./http", () => ({ http: { get: vi.fn(), post: vi.fn(), put: vi.fn(), delete: vi.fn() } }));

describe("RecommendationService.sendFeedback", () => {
  beforeEach(() => vi.clearAllMocks());

  it("posts the rating, conversation id, and item ids to /recommendations/feedback", async () => {
    vi.mocked(http.post).mockResolvedValueOnce({ data: { success: true } });

    await RecommendationService.sendFeedback({
      rating: "up",
      conversationId: "conv-1",
      itemIds: ["item-1", "item-2"],
    });

    expect(http.post).toHaveBeenCalledWith("/recommendations/feedback", {
      rating: "up",
      conversation_id: "conv-1",
      item_ids: ["item-1", "item-2"],
    });
  });

  it("propagates the error when the backend request fails", async () => {
    vi.mocked(http.post).mockRejectedValueOnce(new Error("Feedback failed."));

    await expect(
      RecommendationService.sendFeedback({ rating: "down", itemIds: ["item-1"] }),
    ).rejects.toThrow("Feedback failed.");
  });
});
