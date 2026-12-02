import { useTranslation } from "react-i18next";

import { useTheme, type ThemeSetting } from "../../contexts/ThemeContext";
import { LanguageToggle } from "../common/LanguageToggle";
import styles from "./AppearanceSettings.module.css";

const options: { value: ThemeSetting; labelKey: "profile.matchDevice" | "profile.light" | "profile.dark" }[] = [
  { value: "system", labelKey: "profile.matchDevice" },
  { value: "day", labelKey: "profile.light" },
  { value: "evening", labelKey: "profile.dark" },
];

export function AppearanceSettings() {
  const { t } = useTranslation();
  const { setting, setSetting } = useTheme();

  return (
    <div>
      <div className={styles.group} role="group" aria-label={t("profile.appearanceGroup")}>
        {options.map((option) => {
          const isActive = setting === option.value;
          return (
            <button
              aria-pressed={isActive}
              className={[styles.option, isActive ? styles.optionActive : ""].join(" ")}
              key={option.value}
              onClick={() => setSetting(option.value)}
              type="button"
            >
              <span className={styles.optionLabel}>{t(option.labelKey)}</span>
            </button>
          );
        })}
      </div>
      <LanguageToggle />
    </div>
  );
}
