import { Search } from "lucide-react";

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
  return (
    <header className={styles.toolbar}>
      <div className={styles.titleGroup}>
        <h1 className={styles.title}>Wardrobe</h1>
        <p className={styles.subtitle}>
          {itemCount} {itemCount === 1 ? "piece" : "pieces"}
          {reviewCount > 0 ? ` · ${reviewCount} waiting for review` : ""}
        </p>
      </div>

      <div className={styles.controls} aria-label="Wardrobe controls">
        <label className={styles.search}>
          <span className="srOnly">Search pieces or brands</span>
          <Search aria-hidden="true" size={16} />
          <input
            className={styles.searchInput}
            onChange={(event) => onSearchChange(event.target.value)}
            placeholder="Search pieces or brands"
            type="search"
            value={searchValue}
          />
        </label>

        <button className={styles.filterButton} onClick={onToggleFilters} type="button">
          Filter
        </button>

        <button className={styles.filterButton} onClick={onAddSeveral} type="button">
          Add several items
        </button>
        <button className={styles.addButton} onClick={onAdd} type="button">
          Add a piece
        </button>
      </div>
    </header>
  );
}
