import type { Category } from "../types/category";
import type { ClothingItem } from "../types/clothingItem";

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
  title: string;
  updatedAt: string;
  messages: StylistMessage[];
  recommendations: StylistRecommendation[];
}

export interface StylistWardrobeContext {
  categories: Category[];
  clothingItems: ClothingItem[];
}

export interface StylistRequest {
  conversationId: string;
  message: string;
  wardrobe: StylistWardrobeContext;
}

export interface StylistResponse {
  message: StylistMessage;
  recommendations: StylistRecommendation[];
}

function createId(prefix: string): string {
  return `${prefix}-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function getOccasion(message: string): string {
  const normalized = message.toLowerCase();

  if (normalized.includes("business") || normalized.includes("meeting")) {
    return "Work";
  }

  if (normalized.includes("summer")) {
    return "Summer";
  }

  if (normalized.includes("travel")) {
    return "Travel";
  }

  if (normalized.includes("elegant") || normalized.includes("date")) {
    return "Evening";
  }

  return "Everyday";
}

function getSeason(message: string): string {
  const normalized = message.toLowerCase();

  if (normalized.includes("summer")) {
    return "Summer";
  }

  if (normalized.includes("winter")) {
    return "Winter";
  }

  return "All season";
}

function choosePreviewItems(items: ClothingItem[], message: string): ClothingItem[] {
  const normalized = message.toLowerCase();
  const preferred = items.filter((item) => {
    if (normalized.includes("black")) {
      return item.color?.toLowerCase().includes("black");
    }

    if (normalized.includes("summer")) {
      return item.season === "Summer" || item.season === "All season";
    }

    return true;
  });

  return (preferred.length > 0 ? preferred : items).slice(0, 4);
}

export class AIService {
  static async sendMessage(request: StylistRequest): Promise<StylistResponse> {
    const selectedItems = choosePreviewItems(
      request.wardrobe.clothingItems,
      request.message,
    );
    const occasion = getOccasion(request.message);
    const season = getSeason(request.message);
    const hasWardrobe = request.wardrobe.clothingItems.length > 0;
    const categoryCount = request.wardrobe.categories.length;

    await new Promise((resolve) => window.setTimeout(resolve, 700));

    return {
      message: {
        id: createId("assistant"),
        content: hasWardrobe
          ? `I would begin with a restrained ${occasion.toLowerCase()} edit from your wardrobe. I considered ${request.wardrobe.clothingItems.length} pieces across ${categoryCount} categories and kept the direction polished, wearable, and softly elevated.`
          : "Your stylist is ready. Add a few wardrobe pieces and I will be able to compose tailored looks from what you already own.",
        createdAt: new Date().toISOString(),
        role: "assistant",
      },
      recommendations: hasWardrobe
        ? [
            {
              id: createId("recommendation"),
              confidence: selectedItems.length >= 3 ? 86 : 68,
              items: selectedItems,
              occasion,
              reasoning:
                "The balance is intentionally minimal: a quiet base, one point of texture, and enough structure to feel considered without looking styled too loudly.",
              season,
              title: `${occasion} Wardrobe Edit`,
            },
          ]
        : [],
    };
  }
}
