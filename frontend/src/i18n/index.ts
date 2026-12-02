import i18n from "i18next";
import { initReactI18next } from "react-i18next";

import en from "./en.json";
import he from "./he.json";

export const LOCALE_STORAGE_KEY = "assorti.locale";
export type AppLocale = "en" | "he";

export function readStoredLocale(): AppLocale | null {
  try {
    const value = window.localStorage.getItem(LOCALE_STORAGE_KEY);
    if (value === "en" || value === "he") {
      return value;
    }
  } catch {
    return null;
  }
  return null;
}

export function detectLocale(): AppLocale {
  const stored = readStoredLocale();
  if (stored) {
    return stored;
  }
  const language = (navigator.language || navigator.languages?.[0] || "en").toLowerCase();
  return language.startsWith("he") ? "he" : "en";
}

export function applyDocumentLocale(locale: string): void {
  const hebrew = locale.toLowerCase().startsWith("he");
  document.documentElement.lang = hebrew ? "he" : "en";
  document.documentElement.dir = hebrew ? "rtl" : "ltr";
}

export function setAppLocale(locale: AppLocale): void {
  try {
    window.localStorage.setItem(LOCALE_STORAGE_KEY, locale);
  } catch {
    // Private mode can block storage; the in-memory language still changes.
  }
  void i18n.changeLanguage(locale);
  applyDocumentLocale(locale);
}

void i18n.use(initReactI18next).init({
  resources: {
    en: { translation: en },
    he: { translation: he },
  },
  lng: detectLocale(),
  fallbackLng: "en",
  interpolation: { escapeValue: false },
  returnNull: false,
});

i18n.on("languageChanged", (locale) => {
  applyDocumentLocale(locale);
});

applyDocumentLocale(i18n.language);

export default i18n;
