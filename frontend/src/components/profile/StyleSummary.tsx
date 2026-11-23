import { useState } from "react";

import { AdeleAvatar } from "../common/AdeleAvatar";
import { StylePreferences, type StylePreferencesValues } from "./StylePreferences";
import styles from "./StyleSummary.module.css";

interface StyleSummaryProps {
  values: StylePreferencesValues;
  onChange: (values: StylePreferencesValues) => void;
}

function ChipRow({ label, items }: { label: string; items: string[] }) {
  if (items.length === 0) {
    return null;
  }

  return (
    <div className={styles.chipRow}>
      <span className={styles.chipRowLabel}>{label}</span>
      <div className={styles.chips}>
        {items.map((item) => (
          <span className={styles.chip} key={item}>
            {item}
          </span>
        ))}
      </div>
    </div>
  );
}

export function StyleSummary({ values, onChange }: StyleSummaryProps) {
  const [isEditing, setIsEditing] = useState(false);
  const hasAnything = values.colors.length > 0 || values.styles.length > 0;

  return (
    <div>
      <div className={styles.headingRow}>
        <p className={styles.description}>Adèle refines this as you plan and wear looks.</p>
        <button className={styles.editLink} onClick={() => setIsEditing((value) => !value)} type="button">
          {isEditing ? "Done" : "Edit style"}
        </button>
      </div>

      {isEditing ? (
        <StylePreferences onChange={onChange} values={values} />
      ) : (
        <div className={styles.summary}>
          <AdeleAvatar size={40} />
          <div className={styles.chipGroups}>
            {hasAnything ? (
              <>
                <ChipRow items={values.colors} label="Colours" />
                <ChipRow items={values.styles} label="Style" />
              </>
            ) : (
              <p className={styles.empty}>No style selected yet — Edit style to add some.</p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
