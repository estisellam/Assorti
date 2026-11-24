export interface ClothingItemImageCrop {
  x: number;
  y: number;
  width: number;
  height: number;
  rotation: 0 | 90 | 180 | 270;
}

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
  image_crop?: ClothingItemImageCrop | null;
  notes: string | null;
  is_favorite: boolean;
  analysis_status?: string | null;
  fashion_metadata?: GarmentFashionMetadata | null;
  analysis_ran?: boolean;
  analysis_failed?: boolean;
  review_needed?: boolean;
  created_at: string;
  updated_at: string;
}

export interface GarmentFashionMetadata {
  schema_version?: string;
  engine_bucket?: string | null;
  scene_type?: string | null;
  field_confidence?: Record<string, number>;
  display_name?: string | null;
  possible_duplicate_item_id?: string | null;
  category?: string | null;
  subcategory?: string | null;
  shoe_type?: string | null;
  heel_category?: string | null;
  primary_color?: string | null;
  color_detail?: string | null;
  secondary_colors?: string[];
  pattern?: string | null;
  pattern_detail?: string | null;
  material?: string | null;
  texture?: string | null;
  fit?: string | null;
  silhouette?: string | null;
  length?: string | null;
  sleeve_length?: string | null;
  neckline?: string | null;
  style_profiles?: Array<{ value: string; confidence: number }>;
  suitable_seasons?: string[];
  occasions?: string[];
  formality_score?: number | null;
  initial_prediction?: Record<string, unknown> | null;
  [key: string]: unknown;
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
