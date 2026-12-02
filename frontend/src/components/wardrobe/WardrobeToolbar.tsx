import { Search } from "lucide-react";
import { useTranslation } from "react-i18next";

import styles from "./WardrobeToolbar.module.css";

interface WardrobeToolbarProps {
  itemCount: number;
  reviewCount: number;
  onAdd: () => void;
  onAddSeveral: () => void;
  onSearchChange: (value: string) => void;
  onToggleFilters: () => void;
  searchValue: string;
}

export function WardrobeToolbar({
  itemCount,
  reviewCount,
  onAdd,
  onAddSeveral,
  onSearchChange,
  onToggleFilters,
  searchValue,
}: WardrobeToolbarProps) {
  const { t } = useTranslation();

  return (
    <header className={styles.toolbar}>
      <div className={styles.titleGroup}>
        <h1 className={styles.title}>{t("nav.wardrobe")}</h1>
        <p className={styles.subtitle}>
          {t(itemCount === 1 ? "counts.piece" : "counts.pieces", { count: itemCount })}
          {reviewCount > 0 ? ` · ${t("counts.waiting", { count: reviewCount })}` : ""}
        </p>
      </div>

      <div className={styles.controls} aria-label={t("wardrobe.controls")}>
        <label className={styles.search}>
          <span className="srOnly">{t("wardrobe.searchLabel")}</span>
          <Search aria-hidden="true" size={16} />
          <input
            className={styles.searchInput}
            onChange={(event) => onSearchChange(event.target.value)}
            placeholder={t("wardrobe.searchPlaceholder")}
            type="search"
            value={searchValue}
          />
        </label>

        <button className={styles.filterButton} onClick={onToggleFilters} type="button">
          {t("common.filter")}
        </button>

        <button className={styles.filterButton} onClick={onAddSeveral} type="button">
          {t("onboarding.several")}
        </button>
        <button className={styles.addButton} onClick={onAdd} type="button">
          {t("onboarding.piece")}
        </button>
      </div>
    </header>
  );
}
