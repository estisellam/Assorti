import i18n from "./index";

export function humanizeToken(value: string): string {
  return value.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

/** Canonical garment keys stay English. Only the visible label changes. */
export function translateToken(value: string): string {
  const key = `taxonomy.${value}`;
  if (i18n.exists(key)) {
    return i18n.t(key);
  }
  return humanizeToken(value);
}

/** Display strings stored in English (chips, filters, category names). */
export function translateLabel(value: string): string {
  const exact = `tags.${value}`;
  if (i18n.exists(exact)) {
    return i18n.t(exact);
  }
  const named = `categoryNames.${value}`;
  if (i18n.exists(named)) {
    return i18n.t(named);
  }
  const token = value.trim().toLowerCase().replace(/[\s-]+/g, "_");
  const taxonomyKey = `taxonomy.${token}`;
  if (i18n.exists(taxonomyKey) && i18n.language.toLowerCase().startsWith("he")) {
    return i18n.t(taxonomyKey);
  }
  return value;
}

export function translateCategoryLabel(name: string, slug?: string | null): string {
  if (slug && i18n.exists(`categories.${slug}`)) {
    return i18n.t(`categories.${slug}`);
  }
  if (name && i18n.exists(`categoryNames.${name}`)) {
    return i18n.t(`categoryNames.${name}`);
  }
  return name;
}

export function activeIntlLocale(): string {
  return i18n.language.toLowerCase().startsWith("he") ? "he-IL" : "en-US";
}
