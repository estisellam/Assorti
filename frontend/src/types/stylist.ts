import type { FollowUpSuggestion, GeneratedOutfitRecommendation } from "./stylistResponse";

export type ChatRole = "assistant" | "user";

export interface StylistMessage {
  id: string;
  content: string;
  createdAt: string;
  role: ChatRole;
  /** Backend-generated outfit card attached to this assistant reply, if any. */
  outfit?: GeneratedOutfitRecommendation | null;
  /** Backend-suggested quick replies for this assistant turn, if any. */
  followUpSuggestions?: FollowUpSuggestion[];
}

export interface StylistConversation {
  id: string;
  /** Real backend conversation id, created lazily on the first message sent. */
  backendId: string | null;
  title: string;
  updatedAt: string;
  messages: StylistMessage[];
  /** False for a conversation loaded from the history list whose messages haven't been fetched yet. */
  messagesLoaded: boolean;
}
