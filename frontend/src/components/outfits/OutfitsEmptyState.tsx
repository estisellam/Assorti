import { Plus } from "lucide-react";

import styles from "./OutfitsEmptyState.module.css";

interface OutfitsEmptyStateProps {
  hasFilters: boolean;
  onCreate: () => void;
}

export function OutfitsEmptyState({ hasFilters, onCreate }: OutfitsEmptyStateProps) {
  return (
    <section className={styles.empty} aria-live="polite">
      <div className={styles.illustration} aria-hidden="true">
        <span className={styles.frame} />
        <span className={styles.cardOne} />
        <span className={styles.cardTwo} />
        <span className={styles.line} />
      </div>
      <h2>{hasFilters ? "No outfits match your edit" : "No outfits yet"}</h2>
      <p>
        {hasFilters
          ? "Ease the filters and let another look surface."
          : "Compose your first look from pieces already in the wardrobe."}
      </p>
      <button className={styles.button} onClick={onCreate} type="button">
        <Plus aria-hidden="true" size={18} />
        Create your first outfit
      </button>
    </section>
  );
}
