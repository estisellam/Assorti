import { garmentLabel, garmentLabelHe } from "./garmentLabels";
import { COLOR_DETAIL_FAMILIES, type GarmentEditFields } from "./garmentTaxonomy";

const TYPE_HE: Record<string, string> = {
  slip_dress: "שמלת סליפ",
  mini_dress: "שמלה מיני",
  midi_dress: "שמלה מידי",
  maxi_dress: "שמלה מקסי",
  dress: "שמלה",
  t_shirt: "טי שרט",
  shirt: "חולצה",
  blouse: "חולצה",
  sweater: "סוודר",
  cardigan: "קרדיגן",
  mule: "מיול",
  slingback: "סלינגבק",
  crescent: "תיק חצי סהר",
  jeans: "ג'ינס",
  trousers: "מכנסיים",
  skirt: "חצאית",
  blazer: "בלייזר",
  jacket: "ז'קט",
  coat: "מעיל",
  sneaker: "סניקרס",
  loafer: "לופרים",
  heel: "עקבים",
  boot: "מגפיים",
  sandal: "סנדלים",
  flat: "נעליים שטוחות",
  tote: "תיק טוט",
  top: "חולצה",
  bottom: "חלק תחתון",
  shoe: "נעליים",
  outer: "עליונית",
  bag: "תיק",
};

const COLOR_ADJ: Record<string, string> = {
  black: "שחורה",
  white: "לבנה",
  ivory: "שנהב",
  navy: "נייבי",
  beige: "בז'",
  blue: "כחולה",
  red: "אדומה",
  pink: "ורודה",
  gray: "אפורה",
  olive: "זית",
  brown: "חומה",
  cream: "קרם",
  burgundy: "בורדו",
  gold: "זהובה",
  silver: "כסופה",
  green: "ירוקה",
  blush: "בלאש",
};

export function garmentHeadlineHe(meta: GarmentEditFields | null | undefined): string {
  if (!meta) {
    return "פריט חדש";
  }
  const typeHe = TYPE_HE[meta.subcategory || ""] || TYPE_HE[meta.engine_bucket || ""] || "פריט";
  const material = meta.material ? garmentLabelHe(meta.material) : "";
  const color = COLOR_ADJ[meta.primary_color || ""] || "";
  const parts = [typeHe, material, color].filter(Boolean);
  return parts.length ? parts.join(" ") : "פריט חדש";
}

export function garmentDetailLineHe(meta: GarmentEditFields | null | undefined): string {
  if (!meta) {
    return "";
  }
  const bits: string[] = [];
  if (meta.length) {
    bits.push(garmentLabelHe(meta.length));
  }
  if (meta.sleeve_length) {
    bits.push(garmentLabelHe(meta.sleeve_length));
  }
  if (meta.neckline) {
    bits.push(garmentLabelHe(meta.neckline));
  }
  if (meta.heel_category) {
    bits.push(garmentLabelHe(meta.heel_category));
  }
  if (meta.fit) {
    bits.push(garmentLabelHe(meta.fit));
  }
  return bits.join(" · ");
}


export function garmentHeadlineEn(meta: GarmentEditFields | null | undefined): string {
  if (!meta) return "New garment";
  const types: Record<string, string> = { t_shirt: "T-shirt", shoe: "shoes", top: "top", bottom: "bottoms", outer: "outerwear", other: "garment", sneaker: "sneakers", loafer: "loafers", boot: "boots", ankle_boot: "ankle boots", heel: "heels", pump: "pumps", flat: "flats", sandal: "sandals", mule: "mules", slide: "slides", slingback: "slingbacks" };
  const token = String(meta.subcategory || meta.shoe_type || meta.bag_type || meta.engine_bucket || "other");
  const type = types[token] ?? token.replace(/_/g, " ");
  const shade = meta.color_detail && COLOR_DETAIL_FAMILIES[meta.color_detail] === meta.primary_color ? meta.color_detail : null;
  const color = String(shade || meta.primary_color || "").replace(/_/g, " ");
  const family = String(meta.primary_color || "");
  const colorName = ["mint", "sage", "emerald", "cobalt", "charcoal"].includes(String(shade)) ? `${color} ${family}` : color;
  const patterns: Record<string, string> = { stripe: "striped", check: "checked", polka_dot: "polka-dot", animal: "animal-print", graphic: "graphic-print", text_logo: "logo-print", color_block: "color-block" };
  let pattern = meta.pattern && meta.pattern !== "solid" && meta.pattern !== "other" ? patterns[meta.pattern] ?? meta.pattern : "";
  if (meta.pattern === "animal" && meta.pattern_detail) pattern = `${meta.pattern_detail}-print`;
  const material = ["denim", "knit", "satin", "velvet", "crochet", "mesh", "suede"].includes(String(meta.material)) ? meta.material : "";
  const length = meta.length && !type.split(" ").includes(meta.length) ? meta.length.replace(/_/g, " ") : "";
  const name = [colorName, pattern, material, length, type].filter(Boolean).join(" ");
  return name.charAt(0).toUpperCase() + name.slice(1);
}

export function garmentDetailLineEn(meta: GarmentEditFields | null | undefined): string {
  return [meta?.length, meta?.sleeve_length, meta?.neckline, meta?.heel_category, meta?.fit, meta?.texture]
    .filter((value): value is string => typeof value === "string" && Boolean(value))
    .map((value) => garmentLabel(value, "en")).join(" · ");
}
