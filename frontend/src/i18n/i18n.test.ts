import { describe, expect, it } from "vitest";

import en from "./en.json";
import he from "./he.json";
import i18n, { applyDocumentLocale, detectLocale, LOCALE_STORAGE_KEY, setAppLocale } from "./index";
import { translateCategoryLabel, translateToken } from "./labels";

function leafKeys(value: unknown, prefix = ""): string[] {
  if (value && typeof value === "object" && !Array.isArray(value)) {
    return Object.entries(value).flatMap(([key, nested]) =>
      leafKeys(nested, prefix ? `${prefix}.${key}` : key),
    );
  }
  return [prefix];
}

describe("locales", () => {
  it("keeps the same keys in English and Hebrew", () => {
    expect(leafKeys(he).sort()).toEqual(leafKeys(en).sort());
  });

  it("detects Hebrew from the browser and prefers a stored choice", () => {
    window.localStorage.removeItem(LOCALE_STORAGE_KEY);
    const descriptor = Object.getOwnPropertyDescriptor(Navigator.prototype, "language");
    Object.defineProperty(navigator, "language", { configurable: true, value: "he-IL" });
    expect(detectLocale()).toBe("he");
    Object.defineProperty(navigator, "language", { configurable: true, value: "en-US" });
    expect(detectLocale()).toBe("en");
    window.localStorage.setItem(LOCALE_STORAGE_KEY, "he");
    expect(detectLocale()).toBe("he");
    if (descriptor) {
      Object.defineProperty(Navigator.prototype, "language", descriptor);
    }
  });

  it("sets document direction and falls back to English", () => {
    setAppLocale("he");
    expect(document.documentElement.dir).toBe("rtl");
    expect(document.documentElement.lang).toBe("he");
    expect(i18n.t("nav.home")).toBe("בית");
    i18n.addResource("en", "translation", "test.onlyEnglish", "Only English");
    expect(i18n.t("test.onlyEnglish", { lng: "he" })).toBe("Only English");
    setAppLocale("en");
    applyDocumentLocale("en");
    expect(document.documentElement.dir).toBe("ltr");
    expect(i18n.t("nav.home")).toBe("Home");
  });

  it("translates garment keys without changing the canonical token", () => {
    setAppLocale("en");
    expect(translateToken("maxi_dress")).toBe("Maxi Dress");
    expect(translateToken("navy")).toBe("Navy");
    expect(translateCategoryLabel("Tops", "tops")).toBe("Tops");
    setAppLocale("he");
    expect(translateToken("maxi_dress")).toBe("שמלת מקסי");
    expect(translateToken("top")).toBe("חולצה");
    expect(translateCategoryLabel("Tops", "tops")).toBe("חולצות");
    expect(translateToken("not_a_real_token")).toBe("Not A Real Token");
    setAppLocale("en");
  });
});
