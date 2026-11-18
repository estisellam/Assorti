export interface ClothingItem {
  id: string;
  name: string;
  category_id: string;
  category_name: string;
  color: string | null;
  brand: string | null;
  size: string | null;
  season: string | null;
  occasion: string | null;
  image_path: string | null;
  notes: string | null;
  is_favorite: boolean;
  created_at: string;
  updated_at: string;
}

export type ClothingItemSort = "newest" | "oldest" | "alphabetical";

export interface ClothingItemPayload {
  name: string;
  category_id: string;
  color: string | null;
  brand: string | null;
  size: string | null;
  season: string | null;
  occasion: string | null;
  image_path: string | null;
  notes: string | null;
  is_favorite: boolean;
}
