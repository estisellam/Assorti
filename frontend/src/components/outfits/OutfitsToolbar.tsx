import { Search } from "lucide-react";

import styles from "./OutfitsToolbar.module.css";
import { useTranslation } from "react-i18next";

interface OutfitsToolbarProps {
  count: number;
  onCreate: () => void;
  onSearchChange: (value: string) => void;
  onToggleFilters: () => void;
  searchValue: string;
}

export function OutfitsToolbar({
  count,
  onCreate,
  onSearchChange,
  onToggleFilters,
  searchValue,
}: OutfitsToolbarProps) {
  const { t } = useTranslation();
  return (
    <header className={styles.toolbar}>
      <div className={styles.titleGroup}>
        <h1 className={styles.title}>Outfits</h1>
        <p className={styles.subtitle}>
          {count} {count === 1 ? "outfit" : "outfits"}
        </p>
      </div>

      <div className={styles.controls}>
        <label className={styles.search}>
          <span className="srOnly">{t("ui.searchOutfits")}</span>
          <Search aria-hidden="true" size={16} />
          <input
            className={styles.searchInput}
            onChange={(event) => onSearchChange(event.target.value)}
            placeholder={t("ui.searchLooks")}
            type="search"
            value={searchValue}
          />
        </label>

        <button className={styles.filterButton} onClick={onToggleFilters} type="button">
          Filter
        </button>

        <button className={styles.createButton} onClick={onCreate} type="button">
          Create outfit
        </button>
      </div>
    </header>
  );
}
