import { http } from "./http";

export type RecommendationRating = "up" | "down" | "heart";

export interface RecommendationFeedbackPayload {
  rating: RecommendationRating;
  conversationId?: string | null;
  itemIds: string[];
}

export class RecommendationService {
  static async sendFeedback(payload: RecommendationFeedbackPayload): Promise<void> {
    await http.post("/recommendations/feedback", {
      rating: payload.rating,
      conversation_id: payload.conversationId ?? null,
      item_ids: payload.itemIds,
    });
  }
}
