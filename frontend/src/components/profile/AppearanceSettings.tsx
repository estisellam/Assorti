import { useTheme, type ThemeSetting } from "../../contexts/ThemeContext";
import styles from "./AppearanceSettings.module.css";

const options: { value: ThemeSetting; label: string; description: string }[] = [
  { value: "system", label: "System", description: "Match your device setting" },
  { value: "day", label: "Day", description: "Always light" },
  { value: "evening", label: "Evening", description: "Always dark" },
];

export function AppearanceSettings() {
  const { setting, setSetting } = useTheme();

  return (
    <div className={styles.group} role="group" aria-label="Appearance">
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
            <span className={styles.optionLabel}>{option.label}</span>
            <span className={styles.optionDescription}>{option.description}</span>
          </button>
        );
      })}
    </div>
  );
}
