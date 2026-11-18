const SLUG_KEYS: Record<string, string> = {
  tops: "wardrobe.categories.tops",
  top: "wardrobe.categories.tops",
  shirts: "wardrobe.categories.tops",
  bottoms: "wardrobe.categories.bottoms",
  pants: "wardrobe.categories.bottoms",
  skirts: "wardrobe.categories.bottoms",
  dresses: "wardrobe.categories.dresses",
  dress: "wardrobe.categories.dresses",
  outerwear: "wardrobe.categories.outerwear",
  jackets: "wardrobe.categories.outerwear",
  coats: "wardrobe.categories.outerwear",
  shoes: "wardrobe.categories.shoes",
  footwear: "wardrobe.categories.shoes",
  accessories: "wardrobe.categories.accessories",
  bags: "wardrobe.categories.accessories",
  "bags-accessories": "wardrobe.categories.accessories",
  activewear: "wardrobe.categories.activewear",
};

const NAME_TO_SLUG: Record<string, string> = {
  tops: "tops",
  bottoms: "bottoms",
  dresses: "dresses",
  outerwear: "outerwear",
  shoes: "shoes",
  accessories: "accessories",
  "bags & accessories": "accessories",
  activewear: "activewear",
};

export function categoryTranslationKey(name: string, slug?: string | null): string | null {
  const fromSlug = slug ? SLUG_KEYS[slug.trim().toLowerCase()] : undefined;
  if (fromSlug) {
    return fromSlug;
  }
  const fromName = NAME_TO_SLUG[name.trim().toLowerCase()];
  return fromName ? SLUG_KEYS[fromName] ?? null : null;
}
