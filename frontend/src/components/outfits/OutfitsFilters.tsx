import type { OutfitsFiltersState } from "../../hooks/useOutfitsData";
import type { OutfitSort } from "../../types/outfit";
import { outfitOccasionOptions, outfitSeasonOptions } from "./outfitOptions";
import styles from "./OutfitsFilters.module.css";
import { useTranslation } from "react-i18next";

interface OutfitsFiltersProps {
  filters: OutfitsFiltersState;
  isOpen: boolean;
  onChange: (filters: OutfitsFiltersState) => void;
  onClear: () => void;
}

export function OutfitsFilters({
  filters,
  isOpen,
  onChange,
  onClear,
}: OutfitsFiltersProps) {
  const { t } = useTranslation();
  if (!isOpen) {
    return null;
  }

  return (
    <section className={styles.panel} aria-label={t("ui.outfitFilters")}>
      <label className={styles.field}>
        <span>Season</span>
        <select
          onChange={(event) => onChange({ ...filters, season: event.target.value })}
          value={filters.season}
        >
          <option value="">{t("ui.allSeasons")}</option>
          {outfitSeasonOptions.map((season) => (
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
          <option value="">{t("ui.allOccasions")}</option>
          {outfitOccasionOptions.map((occasion) => (
            <option key={occasion} value={occasion}>
              {occasion}
            </option>
          ))}
        </select>
      </label>

      <label className={styles.field}>
        <span>{t("ui.sortBy")}</span>
        <select
          onChange={(event) =>
            onChange({ ...filters, sort: event.target.value as OutfitSort })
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
        <span>{t("ui.favoritesOnly")}</span>
      </label>

      <button className={styles.clearButton} onClick={onClear} type="button">
        Clear filters
      </button>
    </section>
  );
}
