import type { ClothingItemSort } from "../../types/clothingItem";
import type { WardrobeFiltersState } from "../../hooks/useWardrobeData";
import { occasionOptions, seasonOptions } from "./wardrobeOptions";
import styles from "./WardrobeFilters.module.css";

interface WardrobeFiltersProps {
  filters: WardrobeFiltersState;
  isOpen: boolean;
  onChange: (filters: WardrobeFiltersState) => void;
  onClear: () => void;
}

export function WardrobeFilters({
  filters,
  isOpen,
  onChange,
  onClear,
}: WardrobeFiltersProps) {
  if (!isOpen) {
    return null;
  }

  return (
    <section className={styles.panel} aria-label="Wardrobe filters">
      <label className={styles.field}>
        <span>Season</span>
        <select
          onChange={(event) => onChange({ ...filters, season: event.target.value })}
          value={filters.season}
        >
          <option value="">All seasons</option>
          {seasonOptions.map((season) => (
            <option key={season} value={season}>
              {season}
            </option>
          ))}
        </select>
      </label>

      <label className={styles.field}>
        <span>Occasion</span>
        <select
          onChange={(event) =>
            onChange({ ...filters, occasion: event.target.value })
          }
          value={filters.occasion}
        >
          <option value="">All occasions</option>
          {occasionOptions.map((occasion) => (
            <option key={occasion} value={occasion}>
              {occasion}
            </option>
          ))}
        </select>
      </label>

      <label className={styles.field}>
        <span>Sort by</span>
        <select
          onChange={(event) =>
            onChange({ ...filters, sort: event.target.value as ClothingItemSort })
          }
          value={filters.sort}
        >
          <option value="newest">Newest</option>
          <option value="oldest">Oldest</option>
          <option value="alphabetical">Alphabetical</option>
        </select>
      </label>

      <label className={styles.check}>
        <input
          checked={filters.favoritesOnly}
          onChange={(event) =>
            onChange({ ...filters, favoritesOnly: event.target.checked })
          }
          type="checkbox"
        />
        <span>Favorites only</span>
      </label>

      <button className={styles.clearButton} onClick={onClear} type="button">
        Clear filters
      </button>
    </section>
  );
}
