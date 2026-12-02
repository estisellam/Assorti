import { beforeEach } from "vitest";

import i18n, { applyDocumentLocale, LOCALE_STORAGE_KEY } from "../i18n";

beforeEach(async () => {
  window.localStorage.removeItem(LOCALE_STORAGE_KEY);
  await i18n.changeLanguage("en");
  applyDocumentLocale("en");
});
