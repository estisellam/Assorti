import { Grid2X2, Heart, Palette, Shirt } from "lucide-react";

import type { Category } from "../../types/category";
import type { ClothingItem } from "../../types/clothingItem";
import styles from "./WardrobeSummary.module.css";

interface WardrobeSummaryProps {
  categories: Category[];
  clothingItems: ClothingItem[];
}

function getFavoriteColors(items: ClothingItem[]): string {
  const colors = Array.from(
    new Set(items.map((item) => item.color).filter(Boolean) as string[]),
  ).slice(0, 3);

  return colors.length > 0 ? colors.join(", ") : "Not set";
}

function getRecentAdditions(items: ClothingItem[]): number {
  const sevenDaysAgo = Date.now() - 7 * 24 * 60 * 60 * 1000;
  return items.filter((item) => new Date(item.created_at).getTime() >= sevenDaysAgo)
    .length;
}

export function WardrobeSummary({
  categories,
  clothingItems,
}: WardrobeSummaryProps) {
  const favoriteCount = clothingItems.filter((item) => item.is_favorite).length;
  const stats = [
    { label: "Items", value: clothingItems.length, icon: Shirt },
    { label: "Categories", value: categories.length, icon: Grid2X2 },
    { label: "Favorites", value: favoriteCount, icon: Heart },
    { label: "Recent", value: getRecentAdditions(clothingItems), icon: Palette },
  ];

  return (
    <section className={styles.summary} aria-label="Wardrobe summary">
      <div className={styles.header}>
        <span>Wardrobe awareness</span>
        <h2>Your closet context</h2>
      </div>

      <div className={styles.stats}>
        {stats.map((stat) => {
          const Icon = stat.icon;
          return (
            <article className={styles.stat} key={stat.label}>
              <Icon aria-hidden="true" size={18} />
              <strong>{stat.value}</strong>
              <span>{stat.label}</span>
            </article>
          );
        })}
      </div>

      <div className={styles.colorNote}>
        <span>Favorite colors</span>
        <strong>{getFavoriteColors(clothingItems)}</strong>
      </div>
    </section>
  );
}
