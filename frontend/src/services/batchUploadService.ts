import { http } from "./http";
import type { ClothingItem, ClothingItemImageCrop } from "../types/clothingItem";

export interface BatchItem {
  id: string;
  label: string;
  color: string | null;
  season: string | null;
  occasion: string | null;
  category_hint: string | null;
  box: { x: number; y: number; width: number; height: number };
  crop_path: string;
  mask_path: string;
  cleaned_path: string;
  tags: Record<string, unknown>;
}

export interface BatchJob {
  id: string;
  status: string;
  message: string;
  stage: string;
  current: number;
  total: number;
  failure: string | null;
  original_path: string | null;
  items: BatchItem[];
}

export interface BatchSaveItem {
  id: string;
  name: string;
  category_id: string;
  color: string | null;
  season: string | null;
  occasion: string | null;
  removed: boolean;
  image_crop: ClothingItemImageCrop | null;
}

export class BatchUploadService {
  static async start(image: File): Promise<BatchJob> {
    const formData = new FormData();
    formData.append("image", image, image.name || "garments.jpg");
    const response = await http.post<BatchJob>("/clothing-items/batch", formData, {
      headers: { "Content-Type": undefined },
    });
    return response.data;
  }

  static async get(jobId: string): Promise<BatchJob> {
    const response = await http.get<BatchJob>(`/clothing-items/batch/${jobId}`);
    return response.data;
  }

  static async save(jobId: string, items: BatchSaveItem[]): Promise<ClothingItem[]> {
    const response = await http.post<ClothingItem[]>(`/clothing-items/batch/${jobId}/save`, { items });
    return response.data;
  }
}
