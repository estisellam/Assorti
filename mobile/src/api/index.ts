import { apiClient } from "./client";
import { AI_REQUEST_TIMEOUT_MS } from "./config";
import type {
  CalendarEvent,
  CalendarEventCreatePayload,
  CalendarEventListResponse,
  CategoryListResponse,
  ClothingItem,
  ClothingItemListResponse,
  ConversationSummary,
  Message,
  OutfitListResponse,
  OutfitResponse,
  SendMessageResponse,
} from "./types";
import type { SseEvent } from "./sse";
import i18n from "../locales/i18n";

let categoriesCache: CategoryListResponse | null = null;
let categoriesInFlight: Promise<CategoryListResponse> | null = null;
const WARDROBE_CACHE_TTL_MS = 1500;
const wardrobeItemsCache = new Map<string, { response: ClothingItemListResponse; timestamp: number }>();
const wardrobeItemsInFlight = new Map<string, Promise<ClothingItemListResponse>>();
let wardrobeCacheGeneration = 0;

function wardrobeCacheKey(categoryId?: string): string {
  return categoryId ?? "__all__";
}

export function clearWardrobeItemsCache(): void {
  categoriesCache = null;
  categoriesInFlight = null;
  wardrobeCacheGeneration += 1;
  wardrobeItemsCache.clear();
  wardrobeItemsInFlight.clear();
}

export const wardrobeService = {
  listItems(categoryId?: string): Promise<ClothingItemListResponse> {
    const key = wardrobeCacheKey(categoryId);
    const cached = wardrobeItemsCache.get(key);
    if (cached && Date.now() - cached.timestamp < WARDROBE_CACHE_TTL_MS) {
      return Promise.resolve(cached.response);
    }
    const existing = wardrobeItemsInFlight.get(key);
    if (existing) {
      return existing;
    }
    const generation = wardrobeCacheGeneration;
    const request = apiClient.get<ClothingItemListResponse>("/clothing-items", {
      category: categoryId,
    }).then((response) => {
      if (generation === wardrobeCacheGeneration && wardrobeItemsInFlight.get(key) === request) {
        wardrobeItemsCache.set(key, { response, timestamp: Date.now() });
        wardrobeItemsInFlight.delete(key);
      }
      return response;
    }).catch((error) => {
      if (wardrobeItemsInFlight.get(key) === request) {
        wardrobeItemsInFlight.delete(key);
      }
      throw error;
    });
    wardrobeItemsInFlight.set(key, request);
    return request;
  },

  listCategories(): Promise<CategoryListResponse> {
    if (categoriesCache) {
      return Promise.resolve(categoriesCache);
    }
    if (!categoriesInFlight) {
      const generation = wardrobeCacheGeneration;
      const request = apiClient.get<CategoryListResponse>("/categories").then((response) => {
        if (generation === wardrobeCacheGeneration && categoriesInFlight === request) {
          categoriesCache = response;
          categoriesInFlight = null;
        }
        return response;
      }).catch((error) => {
        if (categoriesInFlight === request) categoriesInFlight = null;
        throw error;
      });
      categoriesInFlight = request;
    }
    return categoriesInFlight;
  },

  createItem(payload: { name: string; category_id: string; color?: string }): Promise<ClothingItem> {
    clearWardrobeItemsCache();
    return apiClient.post<ClothingItem>("/clothing-items", payload).then((item) => {
      clearWardrobeItemsCache();
      return item;
    });
  },

  getItem(itemId: string): Promise<ClothingItem> {
    return apiClient.get<ClothingItem>(`/clothing-items/${itemId}`);
  },

  updateItem(itemId: string, payload: Record<string, unknown>): Promise<ClothingItem> {
    clearWardrobeItemsCache();
    return apiClient.put<ClothingItem>(`/clothing-items/${itemId}`, payload).then((item) => {
      clearWardrobeItemsCache();
      return item;
    });
  },

  confirmFashionMetadata(
    itemId: string,
    fashion_metadata: NonNullable<ClothingItem["fashion_metadata"]>,
  ): Promise<ClothingItem> {
    clearWardrobeItemsCache();
    return apiClient.put<ClothingItem>(`/clothing-items/${itemId}/fashion-metadata`, {
      fashion_metadata,
    }).then((item) => {
      clearWardrobeItemsCache();
      return item;
    });
  },

  reanalyze(itemId: string): Promise<ClothingItem> {
    clearWardrobeItemsCache();
    return apiClient.post<ClothingItem>(`/clothing-items/${itemId}/reanalyze`, {}, AI_REQUEST_TIMEOUT_MS).then((item) => {
      clearWardrobeItemsCache();
      return item;
    });
  },

  uploadItemImage(itemId: string, formData: FormData): Promise<ClothingItem> {
    clearWardrobeItemsCache();
    return apiClient.postForm<ClothingItem>(
      `/clothing-items/${itemId}/image`,
      formData,
      AI_REQUEST_TIMEOUT_MS,
    ).then((item) => {
      clearWardrobeItemsCache();
      return item;
    });
  },

  deleteItem(itemId: string): Promise<void> {
    clearWardrobeItemsCache();
    return apiClient.delete(`/clothing-items/${itemId}`).then(() => {
      clearWardrobeItemsCache();
    });
  },
};

export type StreamMessageOptions = {
  locale?: string;
  request_id?: string;
  explicit_intent?: string;
  requested_style?: string;
  requested_occasion?: string;
  requested_season?: string;
  creativity_level?: number;
  must_include_item_ids?: string[];
};

export const chatService = {
  listConversations(): Promise<{ items: ConversationSummary[]; total: number }> {
    return apiClient.get("/conversations", { page: "1", page_size: "20" });
  },

  createConversation(title?: string): Promise<ConversationSummary> {
    return apiClient.post("/conversations", title ? { title } : {});
  },

  getConversation(conversationId: string): Promise<{
    id: string;
    title: string;
    messages: Message[];
  }> {
    return apiClient.get(`/conversations/${conversationId}`);
  },

  sendMessage(
    conversationId: string,
    content: string,
    options?: StreamMessageOptions,
  ): Promise<SendMessageResponse> {
    return apiClient.post(
      `/conversations/${conversationId}/messages`,
      { content, ...options, locale: "en" },
      AI_REQUEST_TIMEOUT_MS,
    );
  },

  streamMessage(
    conversationId: string,
    content: string,
    onEvent: (event: SseEvent) => void,
    options?: StreamMessageOptions,
    signal?: AbortSignal,
  ): AsyncGenerator<SseEvent, SendMessageResponse | undefined> {
    return apiClient.streamSse(
      `/conversations/${conversationId}/chat/stream`,
      { content, ...options, locale: "en" },
      onEvent,
      signal,
    );
  },

  cancelGeneration(conversationId: string, requestId?: string): Promise<{ cancelled: boolean }> {
    const query = requestId ? `?request_id=${encodeURIComponent(requestId)}` : "";
    return apiClient.post(`/conversations/${conversationId}/chat/cancel${query}`);
  },
};

export const calendarService = {
  list(limit?: number): Promise<CalendarEventListResponse> {
    return apiClient.get<CalendarEventListResponse>("/calendar-events", {
      ...(limit ? { limit: String(limit) } : {}),
    });
  },

  listUpcoming(limit?: number): Promise<CalendarEventListResponse> {
    return apiClient.get<CalendarEventListResponse>("/calendar-events", {
      upcoming: "true",
      ...(limit ? { limit: String(limit) } : {}),
    });
  },

  create(payload: CalendarEventCreatePayload): Promise<CalendarEvent> {
    return apiClient.post<CalendarEvent>("/calendar-events", payload);
  },

  update(eventId: string, payload: Partial<CalendarEventCreatePayload>): Promise<CalendarEvent> {
    return apiClient.patch<CalendarEvent>(`/calendar-events/${eventId}`, payload);
  },

  delete(eventId: string): Promise<void> {
    return apiClient.delete<void>(`/calendar-events/${eventId}`);
  },
};

export type OutfitCreatePayload = {
  name: string;
  description?: string | null;
  occasion?: string | null;
  style_label?: string | null;
  source_conversation_id?: string | null;
  generated_by?: string;
};

export const outfitService = {
  list(sort = "newest"): Promise<OutfitListResponse> {
    return apiClient.get<OutfitListResponse>("/outfits", { sort });
  },

  async saveGeneratedOutfit(
    outfit: import("./types").GeneratedOutfitRecommendation,
    conversationId?: string | null,
  ): Promise<OutfitResponse> {
    const created = await apiClient.post<OutfitResponse>("/outfits", {
      name: outfit.name ?? "Suggested outfit",
      description: outfit.reasoning_summary ?? outfit.stylist_notes ?? null,
      occasion: outfit.occasion ?? null,
      style_label: outfit.style_label ?? null,
      source_conversation_id: conversationId ?? null,
      generated_by: "adele",
    });
    for (const itemId of outfit.item_ids) {
      await apiClient.post(`/outfits/${created.id}/items`, {
        clothing_item_id: itemId,
      });
    }
    return created;
  },

  deleteOutfit(outfitId: string): Promise<void> {
    return apiClient.delete(`/outfits/${outfitId}`);
  },
};

export const recommendationService = {
  sendFeedback(payload: {
    rating: "up" | "down" | "heart";
    conversation_id?: string | null;
    item_ids?: string[];
  }): Promise<{ success: boolean }> {
    return apiClient.post("/recommendations/feedback", payload);
  },
  reviewLearned(payload: { dimension: string; value: string; confirmed: boolean }): Promise<{ success: boolean }> {
    return apiClient.post("/recommendations/learned-signals/review", payload);
  },
  patchConstraints(payload: { no_heels?: boolean }): Promise<{ success: boolean }> {
    return apiClient.patch("/recommendations/constraints", payload);
  },
};

export const analyticsService = {
  loadWardrobeAnalytics(): Promise<Record<string, unknown>> {
    return apiClient.get("/wardrobe/analytics");
  },
};
