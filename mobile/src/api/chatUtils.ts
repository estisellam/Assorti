import type { GeneratedOutfitRecommendation, Message, SendMessageResponse } from "./types";

export function formatInsightBullets(text: string | null | undefined): string[] {
  if (!text?.trim()) {
    return [];
  }
  return text
    .split(/\n+|•|(?<=[.!?])\s+/)
    .map((line) => line.replace(/^[-–]\s*/, "").trim())
    .filter((line) => line.length > 1)
    .slice(0, 8);
}

export function detectLanguage(content: string): "he" | "en" {
  if (/[\u0590-\u05FF]/.test(content)) {
    return "he";
  }
  return "en";
}

export function detectMessageLocale(content: string): "he" | "en" {
  return detectLanguage(content);
}

function asIdList(value: unknown): string[] {
  if (!Array.isArray(value)) {
    return [];
  }
  return value.map((id) => String(id)).filter(Boolean);
}

function structuredFrom(
  response: SendMessageResponse | null | undefined,
): Record<string, unknown> | null {
  if (!response) {
    return null;
  }
  const payload =
    (response.structured_response as Record<string, unknown> | undefined) ??
    (response.assistant_message?.structured_payload as Record<string, unknown> | undefined);
  return payload ?? null;
}

function normalizeOutfit(
  outfit: GeneratedOutfitRecommendation | Record<string, unknown> | null | undefined,
): GeneratedOutfitRecommendation | null {
  if (!outfit || typeof outfit !== "object") {
    return null;
  }
  const itemIds = asIdList((outfit as GeneratedOutfitRecommendation).item_ids);
  if (itemIds.length === 0) {
    return null;
  }
  return { ...(outfit as GeneratedOutfitRecommendation), item_ids: itemIds };
}

function outfitFromRecommendedIds(
  structured: Record<string, unknown>,
): GeneratedOutfitRecommendation | null {
  const fromItems = asIdList(structured.recommended_item_ids);
  const fromDetails = asIdList(
    Array.isArray(structured.item_recommendations)
      ? structured.item_recommendations.map((entry) =>
          entry && typeof entry === "object" ? (entry as { item_id?: unknown }).item_id : null,
        )
      : [],
  );
  const itemIds = fromItems.length ? fromItems : fromDetails;
  if (!itemIds.length) {
    return null;
  }
  const explainability =
    structured.explainability && typeof structured.explainability === "object"
      ? (structured.explainability as { summary?: string })
      : null;
  const explanations = Array.isArray(structured.explanations)
    ? (structured.explanations as Array<{ summary?: string; explanation?: string }>)
    : [];
  return {
    item_ids: itemIds,
    overall_score: typeof structured.confidence === "number" ? structured.confidence : undefined,
    reasoning_summary: explainability?.summary ?? explanations[0]?.summary ?? null,
    stylist_notes: explanations[0]?.explanation ?? null,
  };
}

/** Extract a generated outfit from any supported response field. */
export function extractGeneratedOutfit(
  response: SendMessageResponse | null | undefined,
): GeneratedOutfitRecommendation | null {
  const structured = structuredFrom(response);
  if (!structured) {
    return null;
  }
  return (
    normalizeOutfit(structured.generated_outfit as GeneratedOutfitRecommendation | undefined) ??
    outfitFromRecommendedIds(structured)
  );
}

export function extractOutfitFromMessage(
  message: Message,
): GeneratedOutfitRecommendation | null {
  const payload = message.structured_payload as unknown as Record<string, unknown> | undefined;
  if (!payload) {
    return null;
  }
  return (
    normalizeOutfit(payload.generated_outfit as GeneratedOutfitRecommendation | undefined) ??
    outfitFromRecommendedIds(payload)
  );
}

export function mergeClothingItems(
  current: Record<string, import("./types").ClothingItem>,
  items: import("./types").ClothingItem[],
): Record<string, import("./types").ClothingItem> {
  const next = { ...current };
  for (const item of items) {
    next[item.id] = item;
  }
  return next;
}

/**
 * Append an SSE token without duplicating previous buffer snapshots.
 * Some transports replay cumulative text; others send incremental deltas.
 */
export function appendStreamingToken(existing: string, token: string): string {
  if (!token) {
    return existing;
  }
  if (!existing) {
    return token;
  }
  if (token === existing || existing.endsWith(token)) {
    return existing;
  }
  if (token.startsWith(existing)) {
    return token;
  }
  if (existing.startsWith(token) && token.length < existing.length) {
    return existing;
  }
  return `${existing}${token}`;
}
