export type UserProfile = {
  id: string;
  email: string;
  display_name: string;
  avatar_url?: string | null;
  style_preferences?: Record<string, unknown> | null;
  created_at?: string;
};

export type ProfileUpdatePayload = {
  email: string;
  first_name: string;
  last_name: string;
  phone?: string;
  birth_date?: string;
  gender?: string;
  address?: string;
  city?: string;
  postal_code?: string;
};

export type TokenResponse = {
  access_token: string;
  token_type: string;
  expires_in: number;
};

export type ClothingItem = {
  id: string;
  name: string;
  category_id: string;
  category_name: string;
  color?: string | null;
  brand?: string | null;
  image_path?: string | null;
  image_url?: string | null;
  is_favorite: boolean;
  analysis_status?: string | null;
  fashion_metadata?: {
    engine_bucket?: string | null;
    category?: string | null;
    subcategory?: string | null;
    primary_color?: string | null;
    color_detail?: string | null;
    material?: string | null;
    length?: string | null;
    sleeve_length?: string | null;
    neckline?: string | null;
    fit?: string | null;
    pattern?: string | null;
    pattern_detail?: string | null;
    heel_category?: string | null;
    shoe_type?: string | null;
    bag_type?: string | null;
    scene_type?: string | null;
    display_name?: string | null;
    possible_duplicate_item_id?: string | null;
    image_variants?: { thumbnail?: string; display?: string; original?: string };
    field_confidence?: Record<string, number>;
    vision_raw?: Record<string, unknown> | null;
    initial_prediction?: Record<string, unknown> | null;
    corrected_fields?: string[];
    correction_diff?: Record<string, { before?: unknown; after?: unknown }>;
    user_corrected?: boolean;
    confirmed_at?: string | null;
    [key: string]: unknown;
  } | null;
  analysis_ran?: boolean;
  analysis_failed?: boolean;
  review_needed?: boolean;
};

export type GeneratedOutfitItem = {
  id: string;
  name?: string;
  category?: string | null;
  image_path?: string | null;
  color?: string | null;
};

export type GeneratedOutfitRecommendation = {
  item_ids: string[];
  overall_score?: number;
  name?: string | null;
  style_label?: string | null;
  occasion?: string | null;
  reasoning_summary?: string | null;
  stylist_notes?: string | null;
  applied_principles?: string[];
  items?: GeneratedOutfitItem[];
};

export type OutfitResponse = {
  id: string;
  name: string;
  occasion?: string | null;
  style_label?: string | null;
  description?: string | null;
  image_path?: string | null;
  clothing_items?: ClothingItem[];
};

export type ClothingItemListResponse = {
  items: ClothingItem[];
  total: number;
};

export type Category = {
  id: string;
  name: string;
  slug: string;
};

export type CategoryListResponse = {
  items: Category[];
  total: number;
};

export type ConversationSummary = {
  id: string;
  title: string;
  updated_at: string;
};

export type Message = {
  id: string;
  role: "user" | "assistant" | string;
  content: string;
  structured_payload?: AdelleStructuredResponse | null;
  created_at: string;
};

export type AdelleStructuredResponse = {
  generated_outfit?: GeneratedOutfitRecommendation | null;
  recommended_item_ids?: string[];
  item_recommendations?: Array<{ item_id?: string; explanation?: string }>;
  explanations?: Array<{ summary?: string; explanation?: string }>;
  explainability?: { summary?: string | null };
  confidence?: number | null;
};

export type SendMessageResponse = {
  conversation_id: string;
  intent: string;
  intent_source: string;
  assistant_message: Message;
  structured_response: AdelleStructuredResponse;
};

export type CalendarEvent = {
  id: string;
  title: string;
  starts_at: string;
  all_day?: boolean;
  occasion: string;
  location?: string | null;
  dress_code?: string | null;
  notes?: string | null;
  outfit_id?: string | null;
  linked_outfit_name?: string | null;
  date_label: string;
};

export type CalendarEventListResponse = {
  items: CalendarEvent[];
  total: number;
};

export type CalendarEventCreatePayload = {
  title: string;
  starts_at: string;
  all_day: boolean;
  occasion: string;
  location?: string | null;
  dress_code?: string | null;
  notes?: string | null;
  outfit_id?: string | null;
};

export type OutfitListResponse = {
  items: OutfitResponse[];
  total: number;
};

export type SseEvent = {
  kind: string;
  data: Record<string, unknown>;
};
