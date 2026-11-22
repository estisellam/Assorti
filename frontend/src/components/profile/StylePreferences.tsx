import { useState } from "react";

import { useAuth } from "../../contexts/AuthContext";
import {
  brandOptions,
  colorOptions,
  occasionOptions,
  seasonOptions,
  styleOptions,
} from "./profileOptions";
import styles from "./StylePreferences.module.css";

export interface StylePreferencesValues {
  brands: string[];
  colors: string[];
  occasions: string[];
  seasons: string[];
  styles: string[];
}

interface StylePreferencesProps {
  values: StylePreferencesValues;
  onChange: (values: StylePreferencesValues) => void;
}

const groups = [
  { key: "colors", label: "Favorite colors", options: colorOptions },
  { key: "seasons", label: "Favorite seasons", options: seasonOptions },
  { key: "occasions", label: "Favorite occasions", options: occasionOptions },
  { key: "styles", label: "Preferred style", options: styleOptions },
  { key: "brands", label: "Favorite brands", options: brandOptions },
] as const;

export function StylePreferences({ values, onChange }: StylePreferencesProps) {
  const { updateStylePreferences } = useAuth();
  const [savedMessage, setSavedMessage] = useState("");
  const [error, setError] = useState("");
  const [isSaving, setIsSaving] = useState(false);

  function toggleValue(key: keyof StylePreferencesValues, value: string): void {
    const currentValues = values[key];
    const nextValues = currentValues.includes(value)
      ? currentValues.filter((item) => item !== value)
      : [...currentValues, value];

    onChange({ ...values, [key]: nextValues });
    setSavedMessage("");
    setError("");
  }

  async function handleSave(): Promise<void> {
    setError("");
    setSavedMessage("");
    setIsSaving(true);
    try {
      await updateStylePreferences(values);
      setSavedMessage("Style preferences saved.");
    } catch (saveError) {
      setError(
        saveError instanceof Error ? saveError.message : "Failed to save style preferences.",
      );
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <div className={styles.preferences} id="style-preferences">
      {groups.map((group) => (
        <fieldset className={styles.group} key={group.key}>
          <legend>{group.label}</legend>
          <div className={styles.chips}>
            {group.options.map((option) => {
              const isSelected = values[group.key].includes(option);

              return (
                <button
                  aria-pressed={isSelected}
                  className={[styles.chip, isSelected ? styles.chipSelected : ""]
                    .filter(Boolean)
                    .join(" ")}
                  key={option}
                  onClick={() => toggleValue(group.key, option)}
                  type="button"
                >
                  {option}
                </button>
              );
            })}
          </div>
        </fieldset>
      ))}

      {error ? <p className={styles.error}>{error}</p> : null}
      {savedMessage ? <p className={styles.success}>{savedMessage}</p> : null}

      <button
        className={styles.saveButton}
        disabled={isSaving}
        onClick={() => {
          void handleSave();
        }}
        type="button"
      >
        {isSaving ? "Saving..." : "Save Preferences"}
      </button>
    </div>
  );
}
