import type { ClothingItem } from "./clothingItem";

export interface Outfit {
  id: string;
  name: string;
  description: string | null;
  season: string | null;
  occasion: string | null;
  is_favorite: boolean;
  image_path: string | null;
  generated_by: string | null;
  source_conversation_id: string | null;
  style_label: string | null;
  color_strategy: string | null;
  created_at: string;
  updated_at: string;
  clothing_items: ClothingItem[];
}

export type OutfitSort = "newest" | "oldest" | "alphabetical";

export interface OutfitPayload {
  name: string;
  description: string | null;
  season: string | null;
  occasion: string | null;
  is_favorite: boolean;
  image_path: string | null;
  generated_by?: string | null;
  source_conversation_id?: string | null;
  style_label?: string | null;
  color_strategy?: string | null;
}
