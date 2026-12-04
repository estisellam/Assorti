import { Check, Search } from "lucide-react";
import { useMemo, useState } from "react";

import type { Category } from "../../types/category";
import type { ClothingItem } from "../../types/clothingItem";
import { resolveMediaUrl } from "../../utils/imageUrl";
import { CroppedGarmentImage } from "../common/CroppedGarmentImage";
import styles from "./ClothingSelector.module.css";
import { useTranslation } from "react-i18next";

interface ClothingSelectorProps {
  categories: Category[];
  clothingItems: ClothingItem[];
  selectedIds: string[];
  onToggle: (item: ClothingItem) => void;
}

export function ClothingSelector({
  categories,
  clothingItems,
  selectedIds,
  onToggle,
}: ClothingSelectorProps) {
  const { t } = useTranslation();
  const [searchTerm, setSearchTerm] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [season, setSeason] = useState("");

  const visibleItems = useMemo(() => {
    const normalizedSearch = searchTerm.trim().toLowerCase();

    return clothingItems.filter((item) => {
      const matchesSearch =
        !normalizedSearch ||
        [item.name, item.brand, item.category_name, item.color]
          .filter(Boolean)
          .join(" ")
          .toLowerCase()
          .includes(normalizedSearch);
      const matchesCategory = !categoryId || item.category_id === categoryId;
      const matchesSeason = !season || item.season === season;

      return matchesSearch && matchesCategory && matchesSeason;
    });
  }, [categoryId, clothingItems, searchTerm, season]);

  const seasons = Array.from(
    new Set(clothingItems.map((item) => item.season).filter(Boolean) as string[]),
  );

  return (
    <section className={styles.selector} aria-label={t("ui.chooseClothing")}>
      <div className={styles.header}>
        <div>
          <span>{t("ui.clothingSelector")}</span>
          <h3>{t("ui.choosePieces")}</h3>
        </div>
        <strong>{selectedIds.length} selected</strong>
      </div>

      <div className={styles.controls}>
        <label className={styles.search}>
          <span className="srOnly">{t("ui.searchClothing")}</span>
          <Search aria-hidden="true" size={18} />
          <input
            onChange={(event) => setSearchTerm(event.target.value)}
            placeholder={t("ui.searchClothing")}
            type="search"
            value={searchTerm}
          />
        </label>

        <label className={styles.selectWrap}>
          <span className="srOnly">{t("ui.filterByCategory")}</span>
          <select onChange={(event) => setCategoryId(event.target.value)} value={categoryId}>
            <option value="">{t("ui.allCategories")}</option>
            {categories.map((category) => (
              <option key={category.id} value={category.id}>
                {category.name}
              </option>
            ))}
          </select>
        </label>

        <label className={styles.selectWrap}>
          <span className="srOnly">{t("ui.filterBySeason")}</span>
          <select onChange={(event) => setSeason(event.target.value)} value={season}>
            <option value="">{t("ui.allSeasons")}</option>
            {seasons.map((seasonOption) => (
              <option key={seasonOption} value={seasonOption}>
                {seasonOption}
              </option>
            ))}
          </select>
        </label>
      </div>

      <div className={styles.grid}>
        {visibleItems.map((item) => {
          const isSelected = selectedIds.includes(item.id);
          const imageUrl = resolveMediaUrl(item.image_path);

          return (
            <button
              aria-pressed={isSelected}
              className={[styles.itemCard, isSelected ? styles.itemCardSelected : ""]
                .filter(Boolean)
                .join(" ")}
              key={item.id}
              onClick={() => onToggle(item)}
              type="button"
            >
              <span className={styles.itemImageWrap}>
                {imageUrl ? (
                  <CroppedGarmentImage
                    alt=""
                    className={`${styles.itemImage} garmentPhoto`}
                    crop={item.image_crop}
                    src={imageUrl}
                  />
                ) : (
                  <span className={styles.itemFallback} aria-hidden="true" />
                )}
                {isSelected ? (
                  <span className={styles.checkBadge}>
                    <Check aria-hidden="true" size={14} />
                  </span>
                ) : null}
              </span>
              <span className={styles.itemName}>{item.name}</span>
              <span className={styles.itemMeta}>{item.category_name}</span>
            </button>
          );
        })}
      </div>
    </section>
  );
}
