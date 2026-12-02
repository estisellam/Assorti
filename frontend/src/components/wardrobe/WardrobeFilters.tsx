import { useTranslation } from "react-i18next";

import { translateLabel } from "../../i18n/labels";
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
  const { t } = useTranslation();

  if (!isOpen) {
    return null;
  }

  return (
    <section className={styles.panel} aria-label={t("wardrobe.filters")}>
      <label className={styles.field}>
        <span>{t("common.season")}</span>
        <select
          onChange={(event) => onChange({ ...filters, season: event.target.value })}
          value={filters.season}
        >
          <option value="">{t("common.allSeasons")}</option>
          {seasonOptions.map((season) => (
            <option key={season} value={season}>
              {translateLabel(season)}
            </option>
          ))}
        </select>
      </label>

      <label className={styles.field}>
        <span>{t("common.occasion")}</span>
        <select
          onChange={(event) =>
            onChange({ ...filters, occasion: event.target.value })
          }
          value={filters.occasion}
        >
          <option value="">{t("common.allOccasions")}</option>
          {occasionOptions.map((occasion) => (
            <option key={occasion} value={occasion}>
              {translateLabel(occasion)}
            </option>
          ))}
        </select>
      </label>

      <label className={styles.field}>
        <span>{t("common.sortBy")}</span>
        <select
          onChange={(event) =>
            onChange({ ...filters, sort: event.target.value as ClothingItemSort })
          }
          value={filters.sort}
        >
          <option value="newest">{t("common.newest")}</option>
          <option value="oldest">{t("common.oldest")}</option>
          <option value="alphabetical">{t("common.alphabetical")}</option>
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
        <span>{t("common.favoritesOnly")}</span>
      </label>

      <button className={styles.clearButton} onClick={onClear} type="button">
        {t("common.clearFilters")}
      </button>
    </section>
  );
}
