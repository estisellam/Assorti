import { getApiBaseUrl, resolveMediaUrl } from "../../api/config";
import type { ClothingItem } from "../../api/types";

export type ClothingImageSource = {
  fashion_metadata?: ClothingItem["fashion_metadata"];
  image_url?: string | null;
  image_path?: string | null;
};

/** Same path order as the wardrobe grid: thumbnail, then URL, then stored path. */
export function clothingImagePath(item: ClothingImageSource | null | undefined): string | null {
  if (!item) {
    return null;
  }
  return item.fashion_metadata?.image_variants?.thumbnail ?? item.image_url ?? item.image_path ?? null;
}

export function clothingImageUri(
  item: ClothingImageSource | null | undefined,
  baseUrl = getApiBaseUrl(),
): string | null {
  return resolveMediaUrl(clothingImagePath(item), baseUrl);
}
