import { Plus } from "lucide-react";

import styles from "./WardrobeEmptyState.module.css";

interface WardrobeEmptyStateProps {
  hasFilters: boolean;
  onAdd: () => void;
}

export function WardrobeEmptyState({ hasFilters, onAdd }: WardrobeEmptyStateProps) {
  return (
    <section className={styles.empty} aria-live="polite">
      <div className={styles.illustration} aria-hidden="true">
        <span className={styles.rail} />
        <span className={styles.hangerOne} />
        <span className={styles.hangerTwo} />
        <span className={styles.garment} />
      </div>
      <h2>{hasFilters ? "No pieces match your edit" : "No clothing items yet"}</h2>
      <p>
        {hasFilters
          ? "Adjust the filters to reveal more of your wardrobe."
          : "Begin with one refined piece and build the closet around it."}
      </p>
      <button className={styles.button} onClick={onAdd} type="button">
        <Plus aria-hidden="true" size={18} />
        Add your first clothing item
      </button>
    </section>
  );
}
