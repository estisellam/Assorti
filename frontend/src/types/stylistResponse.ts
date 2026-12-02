/** Mirrors the renderable subset of backend AdelleStructuredResponse (structured_response.py). */

import type { ClothingItemImageCrop } from "./clothingItem";

export interface GeneratedOutfitItemSnapshot {
  id: string;
  name?: string;
  category?: string | null;
  image_path?: string | null;
  image_crop?: ClothingItemImageCrop | null;
  color?: string | null;
}

export interface GeneratedOutfitRecommendation {
  item_ids: string[];
  overall_score?: number;
  name?: string | null;
  style_label?: string | null;
  occasion?: string | null;
  dominant_palette?: string | null;
  style_family?: string | null;
  stylist_notes?: string | null;
  applied_principles?: string[];
  confidence?: number | null;
  reasoning_summary?: string | null;
  generated_from?: string[];
  items?: GeneratedOutfitItemSnapshot[];
}

export interface RecommendationExplainability {
  summary?: string | null;
}

export interface FollowUpSuggestion {
  label: string;
  message: string;
}

export interface AdelleStructuredResponse {
  recommended_item_ids?: string[];
  generated_outfit?: GeneratedOutfitRecommendation | null;
  explainability?: RecommendationExplainability | null;
  follow_up_suggestions?: FollowUpSuggestion[];
}
