export type LocaleDirection = "ltr" | "rtl";

export function getLocaleDirection(language?: string): LocaleDirection {
  return language?.startsWith("he") ? "rtl" : "ltr";
}

export function isRtlLocale(language?: string): boolean {
  return getLocaleDirection(language) === "rtl";
}
