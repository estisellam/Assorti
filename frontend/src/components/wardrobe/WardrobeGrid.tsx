import { useTranslation } from "react-i18next";

import type { ClothingItem } from "../../types/clothingItem";
import { WardrobeCard } from "./WardrobeCard";
import styles from "./WardrobeGrid.module.css";

interface WardrobeGridProps {
  items: ClothingItem[];
  onDelete: (item: ClothingItem) => void;
  onEdit: (item: ClothingItem) => void;
  onReview?: (item: ClothingItem) => void;
  onToggleFavorite: (item: ClothingItem) => void;
}

export function WardrobeGrid({ items, onDelete, onEdit, onReview, onToggleFavorite }: WardrobeGridProps) {
  const { t } = useTranslation();

  return (
    <section className={styles.grid} aria-label={t("wardrobe.items")}>
      {items.map((item) => (
        <WardrobeCard
          item={item}
          key={item.id}
          onDelete={() => onDelete(item)}
          onEdit={() => onEdit(item)}
          onReview={() => onReview?.(item)}
          onToggleFavorite={() => onToggleFavorite(item)}
        />
      ))}
    </section>
  );
}
