import { useTranslation } from "react-i18next";

import { setAppLocale, type AppLocale } from "../../i18n";
import styles from "./LanguageToggle.module.css";

export function LanguageToggle() {
  const { i18n, t } = useTranslation();
  const locale: AppLocale = i18n.language.toLowerCase().startsWith("he") ? "he" : "en";

  return (
    <div className={styles.toggle} role="group" aria-label={t("language.label")}>
      <button
        aria-pressed={locale === "en"}
        className={locale === "en" ? styles.active : undefined}
        onClick={() => setAppLocale("en")}
        type="button"
      >
        EN
      </button>
      <span aria-hidden="true">/</span>
      <button
        aria-pressed={locale === "he"}
        className={locale === "he" ? styles.active : undefined}
        onClick={() => setAppLocale("he")}
        type="button"
      >
        עב
      </button>
    </div>
  );
}
