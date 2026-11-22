import { http } from "./http";
import type { ApiListResponse } from "../types/api";
import type { Outfit, OutfitPayload, OutfitSort } from "../types/outfit";
import type { GeneratedOutfitRecommendation } from "../types/stylistResponse";

export interface OutfitListParams {
  season?: string;
  occasion?: string;
  favorites_only?: boolean;
  sort?: OutfitSort;
}

export class OutfitService {
  static async list(params: OutfitListParams = {}): Promise<ApiListResponse<Outfit>> {
    const response = await http.get<ApiListResponse<Outfit>>("/outfits", {
      params,
    });
    return response.data;
  }

  static async create(payload: OutfitPayload): Promise<Outfit> {
    const response = await http.post<Outfit>("/outfits", payload);
    return response.data;
  }

  static async update(id: string, payload: Partial<OutfitPayload>): Promise<Outfit> {
    const response = await http.put<Outfit>(`/outfits/${id}`, payload);
    return response.data;
  }

  static async delete(id: string): Promise<void> {
    await http.delete(`/outfits/${id}`);
  }

  static async addItem(outfitId: string, clothingItemId: string): Promise<Outfit> {
    const response = await http.post<Outfit>(`/outfits/${outfitId}/items`, {
      clothing_item_id: clothingItemId,
    });
    return response.data;
  }

  /** Saves a chat-generated outfit card: creates the outfit, then links each item. */
  static async saveGeneratedOutfit(
    outfit: GeneratedOutfitRecommendation,
    conversationId: string | null,
  ): Promise<Outfit> {
    const created = await OutfitService.create({
      name: outfit.name ?? "Suggested outfit",
      description: outfit.reasoning_summary ?? outfit.stylist_notes ?? null,
      season: null,
      occasion: outfit.occasion ?? null,
      is_favorite: false,
      image_path: null,
      generated_by: "adele",
      source_conversation_id: conversationId ?? null,
      style_label: outfit.style_label ?? null,
      color_strategy: outfit.dominant_palette ?? null,
    });

    for (const itemId of outfit.item_ids) {
      await OutfitService.addItem(created.id, itemId);
    }

    return created;
  }
}

export async function getOutfits(
  params: OutfitListParams = {},
): Promise<ApiListResponse<Outfit>> {
  return OutfitService.list(params);
}
