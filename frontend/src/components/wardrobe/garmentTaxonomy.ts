// Copy of mobile/src/components/wardrobe/garmentTaxonomy.ts; consolidate in a shared package in a later phase.
/** Mirrors backend/app/ai/styling/garment_vocab.py. Canonical tokens only. */

export const REVIEW_BUCKETS = ["top", "bottom", "dress", "outer", "shoe", "bag", "belt", "scarf", "jewelry", "hat", "watch", "sunglasses", "other"] as const;
export type ReviewBucket = (typeof REVIEW_BUCKETS)[number];

export const SUBTYPES: Record<string, readonly string[]> = {
  "top": [
    "blouse",
    "bodysuit",
    "camisole",
    "crop_top",
    "hoodie",
    "polo",
    "shirt",
    "sweater",
    "t_shirt",
    "tank",
    "tunic",
    "vest"
  ],
  "bottom": [
    "jeans",
    "leggings",
    "maxi_skirt",
    "midi_skirt",
    "mini_skirt",
    "shorts",
    "skirt",
    "trousers",
    "wide_leg_trousers"
  ],
  "dress": [
    "maxi_dress",
    "midi_dress",
    "mini_dress",
    "shirt_dress",
    "slip_dress"
  ],
  "shoe": [
    "ankle_boot",
    "boot",
    "flat",
    "heel",
    "loafer",
    "mule",
    "pump",
    "sandal",
    "slide",
    "slingback",
    "sneaker"
  ],
  "outer": [
    "blazer",
    "cardigan",
    "coat",
    "denim_jacket",
    "jacket",
    "leather_jacket",
    "overshirt",
    "trench"
  ],
  "bag": [
    "backpack",
    "bucket_bag",
    "clutch",
    "crescent",
    "crossbody",
    "shoulder",
    "shoulder_bag",
    "tote"
  ],
  "belt": [
    "chain_belt",
    "waist_belt"
  ],
  "scarf": [
    "scarf",
    "shawl",
    "stole"
  ],
  "jewelry": [
    "bracelet",
    "brooch",
    "earrings",
    "necklace",
    "ring"
  ],
  "hat": [
    "beanie",
    "beret",
    "cap",
    "sun_hat"
  ],
  "watch": [
    "watch"
  ],
  "sunglasses": [
    "sunglasses"
  ],
  "other": [
    "ankle_socks",
    "crew_socks",
    "gloves",
    "hair_clip",
    "headband",
    "hosiery",
    "knee_high_socks",
    "pantyhose",
    "socks",
    "stockings",
    "tights"
  ]
};

export const COLORS = ["beige", "black", "blue", "blush", "brown", "burgundy", "cream", "gold", "gray", "green", "ivory", "navy", "olive", "orange", "pink", "purple", "red", "silver", "teal", "white", "yellow"] as const;
export const PATTERNS = ["abstract", "animal", "check", "color_block", "floral", "geometric", "graphic", "other", "plaid", "polka_dot", "print", "solid", "stripe", "text_logo"] as const;
export const PATTERN_DETAILS = ["leopard", "snake", "zebra"] as const;
export const COLOR_DETAILS = ["camel", "charcoal", "chocolate", "cobalt", "dark_gray", "dusty_pink", "emerald", "espresso", "forest_green", "fuchsia", "lavender", "light_blue", "light_gray", "lilac", "mauve", "mint", "mustard", "pale_yellow", "powder_blue", "royal_blue", "rust", "sage", "sky_blue", "taupe", "terracotta", "turquoise"] as const;
export const MATERIALS = ["chiffon", "cotton", "crochet", "denim", "jersey", "knit", "leather", "linen", "mesh", "other", "satin", "silk", "suede", "synthetic", "velvet", "wool"] as const;
export const FITS = ["fitted", "oversized", "regular", "relaxed", "slim"] as const;
// Shape/cut, distinct from FITS (tightness) — e.g. an A-line skirt is "regular"
// fit but "a_line" silhouette.
export const SILHOUETTES = ["a_line", "bodycon", "fit_and_flare", "flared", "pencil", "pleated", "regular", "shift", "straight", "wrap"] as const;
export const STYLES = ["bohemian", "classic", "edgy", "glam", "minimalist", "old_money", "romantic", "sporty", "streetwear"] as const;
export const SEASONS = ["all_season", "fall", "spring", "summer", "winter"] as const;
export const OCCASIONS = ["casual", "everyday", "evening", "formal", "travel", "work"] as const;
export const SLEEVES = ["long", "short", "sleeveless", "three_quarter"] as const;
export const NECKLINES = ["collar", "crew", "scoop", "turtleneck", "v_neck"] as const;
export const HEEL_CATEGORIES = ["block", "flat", "kitten", "stiletto", "wedge"] as const;
export const TEXTURES = ["chunky_knit", "crochet_open_knit", "fine_knit", "fuzzy", "lace", "other", "pleated", "quilted", "ribbed", "sheer", "smooth", "structured", "washed"] as const;
export const LAYER_ROLES = ["base", "mid", "outer", "standalone"] as const;
export const PATTERN_SCALES = ["bold", "medium", "subtle"] as const;
export const COLOR_DETAIL_FAMILIES: Record<string, string> = {
  "mint": "green",
  "sage": "green",
  "forest_green": "green",
  "emerald": "green",
  "light_blue": "blue",
  "sky_blue": "blue",
  "powder_blue": "blue",
  "cobalt": "blue",
  "royal_blue": "blue",
  "charcoal": "gray",
  "light_gray": "gray",
  "dark_gray": "gray",
  "dusty_pink": "pink",
  "fuchsia": "pink",
  "lavender": "purple",
  "lilac": "purple",
  "mauve": "purple",
  "mustard": "yellow",
  "pale_yellow": "yellow",
  "rust": "orange",
  "terracotta": "orange",
  "taupe": "beige",
  "camel": "brown",
  "chocolate": "brown",
  "espresso": "brown",
  "turquoise": "teal"
};
export const LENGTHS_BY_BUCKET: Record<string, readonly string[]> = {
  "dress": [
    "maxi",
    "midi",
    "mini"
  ],
  "bottom": [
    "ankle",
    "cropped",
    "full",
    "maxi",
    "midi",
    "mini"
  ],
  "top": [
    "cropped"
  ],
  "outer": [
    "cropped"
  ],
  "other": [
    "ankle",
    "crew",
    "full",
    "knee_high",
    "thigh_high"
  ]
};
export const BUCKET_TO_CATEGORY_SLUG: Record<string, string> = {
  "top": "tops",
  "bottom": "bottoms",
  "dress": "dresses",
  "outer": "outerwear",
  "shoe": "shoes",
  "bag": "bags",
  "belt": "accessories",
  "scarf": "accessories",
  "jewelry": "accessories",
  "hat": "accessories",
  "watch": "accessories",
  "sunglasses": "accessories",
  "other": "accessories"
};

// Skirts share the "bottom" engine bucket with trousers/jeans/shorts, but get
// their own wardrobe category, separate from "Bottoms". Mirrors
// backend/app/ai/styling/garment_vocab.py's category_slug_for.
export const SKIRT_SUBTYPES: readonly string[] = ["mini_skirt", "midi_skirt", "maxi_skirt", "skirt"];

export const UNCLASSIFIED_SLUG = "unclassified";

export function pendingClassificationCategoryId(
  categories: readonly { id: string; slug: string }[],
): string {
  const pending = categories.find((category) => category.slug === UNCLASSIFIED_SLUG);
  if (pending) {
    return pending.id;
  }
  const notTop = categories.find((category) => category.slug !== "tops");
  return notTop?.id ?? categories[0]?.id ?? "";
}

export function categorySlugFor(bucket: string | null | undefined, subtype: string | null | undefined): string | null {
  if (bucket === "bottom" && subtype && SKIRT_SUBTYPES.includes(subtype)) {
    return "skirts";
  }
  return BUCKET_TO_CATEGORY_SLUG[bucket ?? ""] ?? null;
}

export const SNAPSHOT_KEYS = [
  "engine_bucket",
  "subcategory",
  "shoe_type",
  "bag_type",
  "heel_category",
  "primary_color",
  "secondary_colors",
  "color_distribution",
  "color_detail",
  "pattern",
  "pattern_detail",
  "material",
  "texture",
  "layer_role",
  "pattern_scale",
  "fit",
  "length",
  "sleeve_length",
  "neckline",
  "scene_type",
] as const;

export type GarmentEditFields = {
  engine_bucket?: string | null;
  subcategory?: string | null;
  shoe_type?: string | null;
  bag_type?: string | null;
  heel_category?: string | null;
  primary_color?: string | null;
  color_detail?: string | null;
  pattern?: string | null;
  pattern_detail?: string | null;
  material?: string | null;
  fit?: string | null;
  silhouette?: string | null;
  length?: string | null;
  sleeve_length?: string | null;
  neckline?: string | null;
  scene_type?: string | null;
  [key: string]: unknown;
};

export function subtypeAllowed(bucket: string | null | undefined, subtype: string | null | undefined): boolean {
  if (!subtype) {
    return true;
  }
  const allowed = SUBTYPES[bucket || ""];
  return Boolean(allowed?.includes(subtype));
}

export function visibleEditFields(bucket: string | null | undefined): Set<string> {
  const fields = new Set([
    "engine_bucket",
    "subcategory",
    "primary_color",
    "secondary_colors",
    "pattern",
    "material",
    "color_detail",
    "pattern_detail",
  ]);
  if (bucket && bucket in LENGTHS_BY_BUCKET) {
    fields.add("length");
  }
  if (bucket === "top" || bucket === "outer" || bucket === "dress") {
    fields.add("sleeve_length");
    fields.add("neckline");
  }
  if (bucket === "top" || bucket === "bottom" || bucket === "dress" || bucket === "outer") {
    fields.add("fit");
    fields.add("silhouette");
  }
  if (bucket === "shoe") {
    fields.add("heel_category");
  }
  return fields;
}

export function applyBucketFieldRules(values: GarmentEditFields): GarmentEditFields {
  const bucket = typeof values.engine_bucket === "string" ? values.engine_bucket : null;
  const next: GarmentEditFields = { ...values };
  const allowedLengths = bucket ? LENGTHS_BY_BUCKET[bucket] : undefined;
  if (!allowedLengths || !next.length || !allowedLengths.includes(next.length)) {
    next.length = null;
  }
  if (bucket !== "top" && bucket !== "outer" && bucket !== "dress") {
    next.sleeve_length = null;
    next.neckline = null;
  }
  if (bucket !== "top" && bucket !== "bottom" && bucket !== "dress" && bucket !== "outer") {
    next.fit = null;
    next.silhouette = null;
  }
  const subtype = typeof next.subcategory === "string" ? next.subcategory : null;
  if (!subtypeAllowed(bucket, subtype)) {
    next.subcategory = null;
  }
  if (bucket !== "shoe") {
    next.shoe_type = null;
    next.heel_category = null;
  } else if (next.subcategory && SUBTYPES.shoe.includes(next.subcategory)) {
    next.shoe_type = next.subcategory;
  }
  if (bucket !== "bag") {
    next.bag_type = null;
  } else if (next.subcategory && SUBTYPES.bag.includes(next.subcategory)) {
    next.bag_type = next.subcategory;
  }
  if (next.color_detail && COLOR_DETAIL_FAMILIES[next.color_detail] !== next.primary_color) {
    next.color_detail = null;
  }
  if (next.pattern !== "animal") {
    next.pattern_detail = null;
  }
  if (!next.pattern || next.pattern === "solid") next.pattern_scale = null;
  return next;
}

export function reconcileForBucket(values: GarmentEditFields, newBucket: string): GarmentEditFields {
  const next: GarmentEditFields = { ...values, engine_bucket: newBucket };
  if (!subtypeAllowed(newBucket, typeof next.subcategory === "string" ? next.subcategory : null)) {
    next.subcategory = null;
    next.shoe_type = null;
    next.bag_type = null;
  }
  return applyBucketFieldRules(next);
}

export function predictionSnapshot(meta: GarmentEditFields): Record<string, unknown> {
  const snap: Record<string, unknown> = {};
  for (const key of SNAPSHOT_KEYS) {
    const value = meta[key];
    snap[key] = value == null || (typeof value === "object" && Object.keys(value).length === 0) ? null : value;
  }
  return snap;
}

export function changedSnapshotKeys(
  initial: Record<string, unknown> | null | undefined,
  current: GarmentEditFields,
): string[] {
  if (!initial) {
    return [];
  }
  const now = predictionSnapshot(current);
  return SNAPSHOT_KEYS.filter((key) =>
    !(["texture", "layer_role", "pattern_scale"].includes(key) && !(key in initial)) &&
    stableSnapshot(initial[key] ?? null) !== stableSnapshot(now[key] ?? null));
}

export function isHebrewToken(value: string): boolean {
  return /[\u0590-\u05FF]/.test(value);
}

export function assertCanonicalToken(value: string | null | undefined): string | null {
  if (!value) {
    return null;
  }
  if (isHebrewToken(value)) {
    throw new Error("Hebrew display labels must not be sent as canonical values");
  }
  return value;
}

function stableSnapshot(value: unknown): string {
  return JSON.stringify(value, (_key, entry) => entry && typeof entry === "object" && !Array.isArray(entry)
    ? Object.fromEntries(Object.entries(entry).sort(([a], [b]) => a.localeCompare(b))) : entry);
}
