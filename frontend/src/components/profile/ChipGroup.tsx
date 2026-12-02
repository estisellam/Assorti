import { Check } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";

import { translateLabel } from "../../i18n/labels";
import { swatchForColor } from "../../utils/colorSwatches";
import styles from "./ChipGroup.module.css";

interface ChipGroupProps {
  label: string;
  hint?: string;
  options: string[];
  selected: string[];
  onToggle: (value: string) => void;
  onAddCustom: (value: string) => void;
  withDot?: boolean;
}

export function ChipGroup({
  label,
  hint,
  options,
  selected,
  onToggle,
  onAddCustom,
  withDot = false,
}: ChipGroupProps) {
  const { t } = useTranslation();
  const [isAdding, setIsAdding] = useState(false);
  const [draft, setDraft] = useState("");

  // Keep showing any already-selected value the user typed in themselves,
  // even once it's no longer the "add your own" draft, so it doesn't vanish.
  const customSelected = selected.filter((value) => !options.includes(value));
  const allOptions = [...options, ...customSelected];

  function submitCustom(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    const trimmed = draft.trim();
    if (trimmed) {
      onAddCustom(trimmed);
    }
    setDraft("");
    setIsAdding(false);
  }

  return (
    <fieldset className={styles.group}>
      <legend className={styles.legend}>
        {label}
        {hint ? <span className={styles.hint}> · {hint}</span> : null}
      </legend>

      <div className={styles.chips}>
        {allOptions.map((option) => {
          const isSelected = selected.includes(option);
          return (
            <button
              aria-pressed={isSelected}
              className={[styles.chip, isSelected ? styles.chipSelected : ""]
                .filter(Boolean)
                .join(" ")}
              key={option}
              onClick={() => onToggle(option)}
              type="button"
            >
              {withDot ? (
                <span
                  aria-hidden="true"
                  className={styles.dot}
                  style={{ background: swatchForColor(option) }}
                />
              ) : null}
              {translateLabel(option)}
              {isSelected ? <Check aria-hidden="true" size={13} /> : null}
            </button>
          );
        })}

        {isAdding ? (
          <form className={styles.addForm} onSubmit={submitCustom}>
            <input
              aria-label={t("chips.addOwn", { label: label.toLowerCase() })}
              autoFocus
              maxLength={40}
              onBlur={() => {
                if (!draft.trim()) {
                  setIsAdding(false);
                }
              }}
              onChange={(event) => setDraft(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Escape") {
                  setDraft("");
                  setIsAdding(false);
                }
              }}
              placeholder={t("chips.placeholder")}
              value={draft}
            />
            {draft.trim() ? (
              <button className={styles.addConfirm} type="submit">
                {t("common.add")}
              </button>
            ) : null}
          </form>
        ) : (
          <button className={styles.addChip} onClick={() => setIsAdding(true)} type="button">
            {t("chips.addYourOwn")}
          </button>
        )}
      </div>
    </fieldset>
  );
}
