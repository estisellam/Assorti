import { useTheme, type ThemeSetting } from "../../contexts/ThemeContext";
import styles from "./AppearanceSettings.module.css";

const options: { value: ThemeSetting; label: string }[] = [
  { value: "system", label: "Match device" },
  { value: "day", label: "Light" },
  { value: "evening", label: "Dark" },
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
          </button>
        );
      })}
    </div>
  );
}
