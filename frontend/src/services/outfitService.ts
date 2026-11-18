import { http } from "./http";
import type { ApiListResponse } from "../types/api";
import type { Outfit, OutfitPayload, OutfitSort } from "../types/outfit";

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
}

export async function getOutfits(
  params: OutfitListParams = {},
): Promise<ApiListResponse<Outfit>> {
  return OutfitService.list(params);
}
