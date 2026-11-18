import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import * as SecureStore from "expo-secure-store";
import { I18nManager } from "react-native";

import en from "./en.json";

export const LANGUAGE_KEY = "assorti_language";

void i18n.use(initReactI18next).init({
  resources: {
    en: { translation: en },
  },
  lng: "en",
  fallbackLng: "en",
  supportedLngs: ["en"],
  interpolation: {
    escapeValue: false,
  },
  parseMissingKeyHandler: (key) => {
    if (__DEV__) {
      console.warn(`[i18n] missing translation: ${key}`);
    }
    return "Something went wrong. Try again.";
  },
  react: {
    useSuspense: false,
  },
});

export async function hydrateLanguage(): Promise<string> {
  // Keep saved preferences intact for future localization; product UI is English.
  const next = "en";
  if (i18n.language !== next) {
    await i18n.changeLanguage(next);
  }
  I18nManager.allowRTL(false);
  I18nManager.forceRTL(false);
  return next;
}

export async function setAppLanguage(language: "en"): Promise<void> {
  await SecureStore.setItemAsync(LANGUAGE_KEY, language);
  await i18n.changeLanguage(language);
  I18nManager.allowRTL(false);
  I18nManager.forceRTL(false);
}

export default i18n;
