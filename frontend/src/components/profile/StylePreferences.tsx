import { useState } from "react";

import { useAuth } from "../../contexts/AuthContext";
import { ChipGroup } from "./ChipGroup";
import {
  brandOptions,
  colorOptions,
  occasionOptions,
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

export function StylePreferences({ values, onChange }: StylePreferencesProps) {
  const { updateStylePreferences } = useAuth();
  const [savedMessage, setSavedMessage] = useState("");
  const [error, setError] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [showMoreOptions, setShowMoreOptions] = useState(false);

  function toggleValue(key: keyof StylePreferencesValues, value: string): void {
    const currentValues = values[key];
    const nextValues = currentValues.includes(value)
      ? currentValues.filter((item) => item !== value)
      : [...currentValues, value];

    onChange({ ...values, [key]: nextValues });
    setSavedMessage("");
    setError("");
  }

  function addCustom(key: keyof StylePreferencesValues, value: string): void {
    const currentValues = values[key];
    if (currentValues.some((item) => item.toLowerCase() === value.toLowerCase())) {
      return;
    }
    onChange({ ...values, [key]: [...currentValues, value] });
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
      <ChipGroup
        hint="type any colour to add it"
        label="Colours you like to wear"
        onAddCustom={(value) => addCustom("colors", value)}
        onToggle={(value) => toggleValue("colors", value)}
        options={colorOptions}
        selected={values.colors}
        withDot
      />

      <ChipGroup
        label="Styles that feel like you"
        onAddCustom={(value) => addCustom("styles", value)}
        onToggle={(value) => toggleValue("styles", value)}
        options={styleOptions}
        selected={values.styles}
      />

      {showMoreOptions ? (
        <>
          <ChipGroup
            label="Occasions"
            onAddCustom={(value) => addCustom("occasions", value)}
            onToggle={(value) => toggleValue("occasions", value)}
            options={occasionOptions}
            selected={values.occasions}
          />
          <ChipGroup
            label="Brands"
            onAddCustom={(value) => addCustom("brands", value)}
            onToggle={(value) => toggleValue("brands", value)}
            options={brandOptions}
            selected={values.brands}
          />
        </>
      ) : null}

      {error ? <p className={styles.error}>{error}</p> : null}
      {savedMessage ? <p className={styles.success}>{savedMessage}</p> : null}

      <div className={styles.actions}>
        <button
          className={styles.saveButton}
          disabled={isSaving}
          onClick={() => {
            void handleSave();
          }}
          type="button"
        >
          {isSaving ? "Saving..." : "Save preferences"}
        </button>
        <button
          className={styles.moreOptionsLink}
          onClick={() => setShowMoreOptions((value) => !value)}
          type="button"
        >
          {showMoreOptions ? "Fewer options" : "More options (brands, occasions)"}
        </button>
      </div>
    </div>
  );
}
