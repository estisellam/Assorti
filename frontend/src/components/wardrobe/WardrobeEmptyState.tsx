import { Plus } from "lucide-react";
import { useTranslation } from "react-i18next";

import styles from "./WardrobeEmptyState.module.css";

interface WardrobeEmptyStateProps {
  hasFilters: boolean;
  onAdd: () => void;
}

export function WardrobeEmptyState({ hasFilters, onAdd }: WardrobeEmptyStateProps) {
  const { t } = useTranslation();

  return (
    <section className={styles.empty} aria-live="polite">
      <div className={styles.illustration} aria-hidden="true">
        <span className={styles.rail} />
        <span className={styles.hangerOne} />
        <span className={styles.hangerTwo} />
        <span className={styles.garment} />
      </div>
      <h2>{hasFilters ? t("wardrobe.emptyFiltered") : t("wardrobe.empty")}</h2>
      <p>
        {hasFilters ? t("wardrobe.emptyFilteredBody") : t("wardrobe.emptyBody")}
      </p>
      <button className={styles.button} onClick={onAdd} type="button">
        <Plus aria-hidden="true" size={18} />
        {t("wardrobe.addFirst")}
      </button>
    </section>
  );
}
