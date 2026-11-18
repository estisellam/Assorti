/** Canonical taxonomy token → Hebrew display. Never persist these labels. */

export const GARMENT_LABEL_HE: Record<string, string> = {
  top: "חולצות ועליוניות",
  bottom: "מכנסיים וחצאיות",
  dress: "שמלות",
  outer: "מעילים ועליוניות",
  shoe: "נעליים",
  bag: "תיקים ואקססוריז",
  belt: "חגורות",
  scarf: "צעיפים",
  jewelry: "תכשיטים",
  hat: "כובעים",
  watch: "שעונים",
  sunglasses: "משקפי שמש",
  other: "אחר",
  school: "בית ספר",
  casual: "קז'ואל",
  work: "עבודה",
  office: "עבודה",
  dinner: "ערב",
  party: "מסיבה",
  wedding: "חתונה",
  evening: "ערב",
  formal: "רשמי",
  everyday: "יום יום",
  travel: "נסיעה",
  weekend: "סוף שבוע",
  business: "עסקי",
  smart_casual: "סמארט קז'ואל",
  cocktail: "קוקטייל",
  black_tie: "בלאק טיי",
  creative: "קריאייטיב",
  vacation: "חופשה",
  t_shirt: "טי שרט",
  shirt: "חולצה",
  blouse: "חולצה",
  sweater: "סוודר",
  cardigan: "קרדיגן",
  tank: "גופייה",
  jeans: "ג'ינס",
  trousers: "מכנסיים",
  skirt: "חצאית",
  shorts: "שורט",
  mini_dress: "שמלה מיני",
  midi_dress: "שמלה מידי",
  maxi_dress: "שמלה מקסי",
  slip_dress: "שמלת סליפ",
  blazer: "בלייזר",
  jacket: "ז'קט",
  coat: "מעיל",
  trench: "טרנץ'",
  sneaker: "סניקרס",
  loafer: "לופרים",
  boot: "מגפיים",
  heel: "עקבים",
  sandal: "סנדלים",
  flat: "שטוח",
  mule: "מיול",
  slingback: "סלינגבק",
  tote: "תיק טוט",
  shoulder: "תיק כתף",
  crossbody: "תיק קרוסבודי",
  clutch: "קלאץ'",
  backpack: "תיק גב",
  crescent: "תיק חצי סהר",
  black: "שחור",
  white: "לבן",
  ivory: "שנהב",
  gray: "אפור",
  navy: "נייבי",
  beige: "בז'",
  brown: "חום",
  olive: "זית",
  blush: "בלאש",
  red: "אדום",
  pink: "ורוד",
  blue: "כחול",
  green: "ירוק",
  gold: "זהב",
  silver: "כסף",
  burgundy: "בורדו",
  cream: "קרם",
  mint: "מנטה",
  purple: "סגול",
  solid: "חלק",
  stripe: "פסים",
  floral: "פרחוני",
  check: "משבצות",
  print: "הדפס",
  animal: "הדפס חייתי",
  leopard: "מנומר",
  zebra: "זברה",
  snake: "נחש",
  cotton: "כותנה",
  denim: "דנים",
  silk: "משי",
  satin: "סאטן",
  wool: "צמר",
  linen: "פשתן",
  leather: "עור",
  knit: "סריג",
  chiffon: "שיפון",
  crochet: "קרושה",
  slim: "צמודה",
  regular: "רגילה",
  relaxed: "רפויה",
  oversized: "אוברסייז",
  fitted: "מותאמת",
  mini: "מיני",
  midi: "מידי",
  maxi: "מקסי",
  cropped: "קרופ",
  ankle: "קרסול",
  full: "מלא",
  sleeveless: "ללא שרוול",
  short: "שרוול קצר",
  three_quarter: "שרוול שלושת רבעי",
  long: "שרוול ארוך",
  crew: "צווארון עגול",
  v_neck: "צווארון וי",
  scoop: "צווארון סקופ",
  turtleneck: "גולף",
  collar: "צווארון",
  block: "בלוק",
  stiletto: "סטיילטו",
  kitten: "קיטן",
  wedge: "וודג'",
};

/** Display-only aliases for legacy wardrobe strings. Do not persist. */
const DISPLAY_ALIASES: Record<string, string> = {
  tops: "top",
  bottoms: "bottom",
  dresses: "dress",
  shoes: "shoe",
  footwear: "shoe",
  outerwear: "outer",
  accessories: "other",
  grey: "gray",
  browen: "brown",
  "multi-color": "multicolor",
  multicolor: "multicolor",
  multi_color: "multicolor",
};

const EXTRA_DISPLAY_HE: Record<string, string> = {
  multicolor: "צבעוני",
};

export const UNKNOWN_LABEL_HE = "לא זוהה";

const warnedTokens = new Set<string>();

function normalizeDisplayKey(token: string): string {
  return token.trim().toLowerCase().replace(/\s+/g, "_").replace(/-/g, "_");
}

export function garmentLabelHe(token: string | null | undefined): string {
  return garmentLabel(token, "he");
}

const GARMENT_LABEL_EN: Record<string, string> = {
  top: "Tops",
  bottom: "Bottoms",
  dress: "Dresses",
  outer: "Outerwear",
  shoe: "Shoes",
  bag: "Bags",
  other: "Hosiery and other accessories",
  belt: "Belts",
  scarf: "Scarves",
  jewelry: "Jewelry",
  hat: "Hats",
  watch: "Watches",
  sunglasses: "Sunglasses",
  t_shirt: "T-shirt",
  shirt: "Shirt",
  blouse: "Blouse",
  sweater: "Sweater",
  cardigan: "Cardigan",
  tank: "Tank",
  blazer: "Blazer",
  jacket: "Jacket",
  coat: "Coat",
  trench: "Trench",
  mini_dress: "Mini dress",
  midi_dress: "Midi dress",
  maxi_dress: "Maxi dress",
  slip_dress: "Slip dress",
  jeans: "Jeans",
  trousers: "Trousers",
  skirt: "Skirt",
  sneaker: "Sneakers",
  loafer: "Loafers",
  boot: "Boots",
  heel: "Heels",
  sandal: "Sandals",
  flat: "Flats",
  mule: "Mules",
  slingback: "Slingbacks",
  red: "Red",
  pink: "Pink",
  white: "White",
  black: "Black",
  gray: "Gray",
  navy: "Navy",
  beige: "Beige",
  brown: "Brown",
  olive: "Olive",
  blush: "Blush",
  blue: "Blue",
  green: "Green",
  gold: "Gold",
  silver: "Silver",
  burgundy: "Burgundy",
  cream: "Cream",
  ivory: "Ivory",
  mint: "Mint",
  purple: "Purple",
  school: "School",
  casual: "Casual",
  work: "Work",
  office: "Work",
  dinner: "Dinner",
  party: "Party",
  wedding: "Wedding",
  evening: "Evening",
  formal: "Formal",
  everyday: "Everyday",
  travel: "Travel",
  weekend: "Weekend",
  business: "Business",
  smart_casual: "Smart casual",
  cocktail: "Cocktail",
  black_tie: "Black tie",
  creative: "Creative",
  vacation: "Vacation",
};

export function garmentLabel(token: string | null | undefined, language = "en"): string {
  if (!token) {
    return language === "en" ? "Not identified" : UNKNOWN_LABEL_HE;
  }
  if (language === "en") {
    const key = normalizeDisplayKey(token);
    const aliased = DISPLAY_ALIASES[key] ?? key;
    return GARMENT_LABEL_EN[aliased] ?? GARMENT_LABEL_EN[token] ?? titleCaseToken(aliased);
  }
  return garmentLabelHeLegacy(token);
}

function titleCaseToken(token: string): string {
  return token.replace(/_/g, " ").replace(/\b\w/g, (char) => char.toUpperCase());
}

function garmentLabelHeLegacy(token: string): string {
  if (!token) {
    return UNKNOWN_LABEL_HE;
  }
  const direct = GARMENT_LABEL_HE[token];
  if (direct) {
    return direct;
  }
  const key = normalizeDisplayKey(token);
  const aliased = DISPLAY_ALIASES[key] ?? DISPLAY_ALIASES[token.trim().toLowerCase()] ?? key;
  const mapped = GARMENT_LABEL_HE[aliased] ?? EXTRA_DISPLAY_HE[aliased];
  if (mapped) {
    return mapped;
  }
  if (typeof __DEV__ !== "undefined" && __DEV__ && !warnedTokens.has(token)) {
    warnedTokens.add(token);
    console.warn(`[garment] unknown taxonomy token: ${token}`);
  }
  return UNKNOWN_LABEL_HE;
}
