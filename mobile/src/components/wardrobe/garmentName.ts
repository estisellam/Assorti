import type { ClothingItem, GeneratedOutfitItem } from "../../api/types";
import { garmentHeadlineEn } from "./garmentDisplay";

type NameableGarment = Pick<ClothingItem, "name" | "category_name" | "color" | "fashion_metadata">;

const RAW_NAME_PATTERNS = [
  /^[a-z]+_[a-z_]+$/,
  /^(?:blue|black|white|red|pink|green|beige|brown|navy|gray|grey)\s+(?:shirt|pants|dress|shoe|shoes|skirt|jeans)$/i,
  /^jeans pants$/i,
];

function isHumanName(name: string | null | undefined): name is string {
  const trimmed = (name ?? "").trim();
  if (!trimmed || /[\u0590-\u05FF]/.test(trimmed)) {
    return false;
  }
  return !RAW_NAME_PATTERNS.some((pattern) => pattern.test(trimmed));
}

function titleCase(value: string): string {
  return value.replace(/\b\w/g, (char) => char.toUpperCase());
}

function naturalEnglishName(color: string, type: string): string {
  if (!color) {
    return type;
  }
  return `${color} ${type.charAt(0).toLowerCase()}${type.slice(1)}`;
}

export function garmentDisplayName(
  item: NameableGarment | GeneratedOutfitItem | null | undefined,
  language: string,
): string {
  if (!item) {
    return "Garment";
  }
  const metadata = "fashion_metadata" in item ? item.fashion_metadata : null;
  const metadataName = typeof metadata?.display_name === "string" ? metadata.display_name.trim() : "";
  if (isHumanName(metadataName)) {
    return metadataName;
  }
  const isConfirmedHumanName =
    !metadata ||
    Boolean(metadata.user_corrected || metadata.confirmed_at || metadata.corrected_fields?.includes("name"));
  if (isConfirmedHumanName && isHumanName(item.name)) {
    return item.name.trim();
  }

  return garmentHeadlineEn({
    ...metadata,
    primary_color: metadata?.primary_color || ("color" in item ? item.color : null),
    subcategory: metadata?.subcategory || metadata?.shoe_type || metadata?.bag_type || metadata?.engine_bucket || ("category_name" in item ? item.category_name : item.category),
  });
}

export function garmentInitials(name: string): string {
  return titleCase(name).slice(0, 2);
}
