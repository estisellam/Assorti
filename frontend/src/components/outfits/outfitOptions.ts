import type { ClothingItem } from "../../types/clothingItem";

export const outfitSeasonOptions = ["Spring", "Summer", "Fall", "Winter", "All season"];

export const outfitOccasionOptions = [
  "Everyday",
  "Work",
  "Evening",
  "Formal",
  "Travel",
  "Weekend",
];

export const previewSlots = ["Top", "Bottom", "Shoes", "Outerwear", "Accessories"] as const;

export type PreviewSlot = (typeof previewSlots)[number];

export function normalizeOptional(value: string): string | null {
  const trimmed = value.trim();
  return trimmed ? trimmed : null;
}

export function getPreviewSlot(item: ClothingItem): PreviewSlot {
  const label = `${item.category_name} ${item.name}`.toLowerCase();

  if (label.includes("shoe") || label.includes("boot") || label.includes("sandal")) {
    return "Shoes";
  }

  if (
    label.includes("coat") ||
    label.includes("jacket") ||
    label.includes("blazer") ||
    label.includes("outer")
  ) {
    return "Outerwear";
  }

  if (
    label.includes("bag") ||
    label.includes("belt") ||
    label.includes("jewel") ||
    label.includes("access")
  ) {
    return "Accessories";
  }

  if (
    label.includes("pant") ||
    label.includes("jean") ||
    label.includes("skirt") ||
    label.includes("short") ||
    label.includes("bottom")
  ) {
    return "Bottom";
  }

  return "Top";
}
