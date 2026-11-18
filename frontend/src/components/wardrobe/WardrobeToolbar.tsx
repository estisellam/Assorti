import { Plus, Search, SlidersHorizontal } from "lucide-react";

import type { ClothingItemSort } from "../../types/clothingItem";
import styles from "./WardrobeToolbar.module.css";

interface WardrobeToolbarProps {
  itemCount: number;
  onAdd: () => void;
  onSearchChange: (value: string) => void;
  onToggleFilters: () => void;
  onSortChange: (value: ClothingItemSort) => void;
  searchValue: string;
  sortValue: ClothingItemSort;
}

export function WardrobeToolbar({
  itemCount,
  onAdd,
  onSearchChange,
  onToggleFilters,
  onSortChange,
  searchValue,
  sortValue,
}: WardrobeToolbarProps) {
  return (
    <header className={styles.toolbar}>
      <div className={styles.titleGroup}>
        <span className={styles.kicker}>Wardrobe</span>
        <h1 className={styles.title}>Curated closet</h1>
        <p className={styles.subtitle}>{itemCount} pieces arranged with intention.</p>
      </div>

      <div className={styles.controls} aria-label="Wardrobe controls">
        <label className={styles.search}>
          <span className="srOnly">Search clothing items</span>
          <Search aria-hidden="true" size={20} />
          <input
            className={styles.searchInput}
            onChange={(event) => onSearchChange(event.target.value)}
            placeholder="Search pieces, brands..."
            type="search"
            value={searchValue}
          />
        </label>

        <button
          aria-label="Toggle wardrobe filters"
          className={styles.iconButton}
          onClick={onToggleFilters}
          type="button"
        >
          <SlidersHorizontal aria-hidden="true" size={20} />
        </button>

        <label className={styles.sort}>
          <span className="srOnly">Sort clothing items</span>
          <select
            className={styles.select}
            onChange={(event) => onSortChange(event.target.value as ClothingItemSort)}
            value={sortValue}
          >
            <option value="newest">Newest</option>
            <option value="oldest">Oldest</option>
            <option value="alphabetical">Alphabetical</option>
          </select>
        </label>

        <button className={styles.addButton} onClick={onAdd} type="button">
          <Plus aria-hidden="true" size={18} />
          Add Clothing
        </button>
      </div>
    </header>
  );
}
