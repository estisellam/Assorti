import { http } from "./http";
import type { ApiListResponse } from "../types/api";
import type {
  ClothingItem,
  ClothingItemPayload,
  ClothingItemSort,
} from "../types/clothingItem";

export interface ClothingItemListParams {
  category?: string;
  color?: string;
  season?: string;
  occasion?: string;
  favorites_only?: boolean;
  sort?: ClothingItemSort;
}

export class ClothingService {
  static async list(
    params: ClothingItemListParams = {},
  ): Promise<ApiListResponse<ClothingItem>> {
    const response = await http.get<ApiListResponse<ClothingItem>>("/clothing-items", {
      params,
    });
    return response.data;
  }

  static async create(payload: ClothingItemPayload): Promise<ClothingItem> {
    const response = await http.post<ClothingItem>("/clothing-items", payload);
    return response.data;
  }

  static async update(
    id: string,
    payload: Partial<ClothingItemPayload>,
  ): Promise<ClothingItem> {
    const response = await http.put<ClothingItem>(`/clothing-items/${id}`, payload);
    return response.data;
  }

  static async delete(id: string): Promise<void> {
    await http.delete(`/clothing-items/${id}`);
  }

  static async uploadImage(id: string, image: File): Promise<ClothingItem> {
    const formData = new FormData();
    formData.append("image", image);

    const response = await http.post<ClothingItem>(
      `/clothing-items/${id}/image`,
      formData,
      {
        headers: {
          "Content-Type": "multipart/form-data",
        },
      },
    );
    return response.data;
  }
}

export async function getClothingItems(
  params: ClothingItemListParams = {},
): Promise<ApiListResponse<ClothingItem>> {
  return ClothingService.list(params);
}
