import type { ClothingItem } from "./clothingItem";

export type ChatRole = "assistant" | "user";

export interface StylistMessage {
  id: string;
  content: string;
  createdAt: string;
  role: ChatRole;
}

export interface StylistRecommendation {
  id: string;
  confidence: number;
  items: ClothingItem[];
  occasion: string;
  reasoning: string;
  season: string;
  title: string;
}

export interface StylistConversation {
  id: string;
  /** Real backend conversation id, created lazily on the first message sent. */
  backendId: string | null;
  title: string;
  updatedAt: string;
  messages: StylistMessage[];
  recommendations: StylistRecommendation[];
  /** False for a conversation loaded from the history list whose messages haven't been fetched yet. */
  messagesLoaded: boolean;
}
