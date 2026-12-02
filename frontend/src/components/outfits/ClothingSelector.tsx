import { Check, Search } from "lucide-react";
import { useMemo, useState } from "react";

import type { Category } from "../../types/category";
import type { ClothingItem } from "../../types/clothingItem";
import { resolveMediaUrl } from "../../utils/imageUrl";
import { CroppedGarmentImage } from "../common/CroppedGarmentImage";
import styles from "./ClothingSelector.module.css";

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
    <section className={styles.selector} aria-label="Choose clothing items">
      <div className={styles.header}>
        <div>
          <span>Clothing selector</span>
          <h3>Choose pieces</h3>
        </div>
        <strong>{selectedIds.length} selected</strong>
      </div>

      <div className={styles.controls}>
        <label className={styles.search}>
          <span className="srOnly">Search clothing</span>
          <Search aria-hidden="true" size={18} />
          <input
            onChange={(event) => setSearchTerm(event.target.value)}
            placeholder="Search clothing"
            type="search"
            value={searchTerm}
          />
        </label>

        <label className={styles.selectWrap}>
          <span className="srOnly">Filter clothing by category</span>
          <select onChange={(event) => setCategoryId(event.target.value)} value={categoryId}>
            <option value="">All categories</option>
            {categories.map((category) => (
              <option key={category.id} value={category.id}>
                {category.name}
              </option>
            ))}
          </select>
        </label>

        <label className={styles.selectWrap}>
          <span className="srOnly">Filter clothing by season</span>
          <select onChange={(event) => setSeason(event.target.value)} value={season}>
            <option value="">All seasons</option>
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
