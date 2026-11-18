import { Plus, Search, SlidersHorizontal } from "lucide-react";

import type { OutfitSort } from "../../types/outfit";
import styles from "./OutfitsToolbar.module.css";

interface OutfitsToolbarProps {
  count: number;
  filtersOpen: boolean;
  onCreate: () => void;
  onSearchChange: (value: string) => void;
  onSortChange: (value: OutfitSort) => void;
  onToggleFilters: () => void;
  searchValue: string;
  sortValue: OutfitSort;
}

export function OutfitsToolbar({
  count,
  filtersOpen,
  onCreate,
  onSearchChange,
  onSortChange,
  onToggleFilters,
  searchValue,
  sortValue,
}: OutfitsToolbarProps) {
  return (
    <header className={styles.toolbar}>
      <div className={styles.titleGroup}>
        <span className={styles.kicker}>Outfits</span>
        <h1 className={styles.title}>Styled looks</h1>
        <p className={styles.subtitle}>{count} outfit edits ready for the week.</p>
      </div>

      <div className={styles.controls}>
        <label className={styles.search}>
          <span className="srOnly">Search outfits</span>
          <Search aria-hidden="true" size={20} />
          <input
            className={styles.searchInput}
            onChange={(event) => onSearchChange(event.target.value)}
            placeholder="Search looks, moods..."
            type="search"
            value={searchValue}
          />
        </label>

        <button
          aria-expanded={filtersOpen}
          aria-label="Toggle outfit filters"
          className={styles.iconButton}
          onClick={onToggleFilters}
          type="button"
        >
          <SlidersHorizontal aria-hidden="true" size={20} />
        </button>

        <label className={styles.sort}>
          <span className="srOnly">Sort outfits</span>
          <select
            className={styles.select}
            onChange={(event) => onSortChange(event.target.value as OutfitSort)}
            value={sortValue}
          >
            <option value="newest">Newest</option>
            <option value="oldest">Oldest</option>
            <option value="alphabetical">Alphabetical</option>
          </select>
        </label>

        <button className={styles.createButton} onClick={onCreate} type="button">
          <Plus aria-hidden="true" size={18} />
          Create Outfit
        </button>
      </div>
    </header>
  );
}
