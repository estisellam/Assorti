import { http } from "./http";
import type { ApiListResponse } from "../types/api";
import type {
  ClothingItem,
  ClothingItemImageCrop,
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
    // Supplying the filename is important for the backend's extension validation.
    formData.append("image", image, image.name || "garment.jpg");

    const response = await http.post<ClothingItem>(
      `/clothing-items/${id}/image`,
      formData,
      // Override the shared JSON default so the browser adds the multipart boundary.
      { headers: { "Content-Type": undefined } },
    );
    return response.data;
  }

  static async removeImage(id: string): Promise<ClothingItem> {
    const response = await http.delete<ClothingItem>(`/clothing-items/${id}/image`);
    return response.data;
  }

  static async updateImageCrop(
    id: string,
    crop: ClothingItemImageCrop | null,
  ): Promise<ClothingItem> {
    const response = await http.put<ClothingItem>(`/clothing-items/${id}/image/crop`, crop);
    return response.data;
  }

  static async confirmFashionMetadata(
    id: string,
    fashion_metadata: NonNullable<ClothingItem["fashion_metadata"]>,
  ): Promise<ClothingItem> {
    const response = await http.put<ClothingItem>(`/clothing-items/${id}/fashion-metadata`, {
      fashion_metadata,
    });
    return response.data;
  }

  static async get(id: string): Promise<ClothingItem> {
    const response = await http.get<ClothingItem>(`/clothing-items/${id}`);
    return response.data;
  }

  static async reanalyze(id: string): Promise<ClothingItem> {
    const response = await http.post<ClothingItem>(`/clothing-items/${id}/reanalyze`, {});
    return response.data;
  }
}

export async function getClothingItems(
  params: ClothingItemListParams = {},
): Promise<ApiListResponse<ClothingItem>> {
  return ClothingService.list(params);
}
