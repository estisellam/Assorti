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
  /** Optional photo Adèle sends as its own beat, before the words. */
  imageSrc?: string;
  imageAlt?: string;
  /** Next step offered inside the bubble, such as contacting her employer. */
  link?: { href: string; label: string };
  /** Short presence line, shown in the chat header when she is away. */
  statusLabel?: string;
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
