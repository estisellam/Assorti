import type { ClothingItem } from "../../types/clothingItem";
import { swatchForColor } from "../../utils/colorSwatches";
import styles from "./WardrobeColorPalette.module.css";
import { useTranslation } from "react-i18next";

interface WardrobeColorPaletteProps {
  clothingItems: ClothingItem[];
  onSelectColor?: (color: string) => void;
}

interface ColorShare {
  color: string;
  count: number;
  percent: number;
}

function computeColorShares(items: ClothingItem[]): ColorShare[] {
  const counts = new Map<string, number>();

  for (const item of items) {
    const color = item.color?.trim();
    if (!color) {
      continue;
    }
    counts.set(color, (counts.get(color) ?? 0) + 1);
  }

  const total = Array.from(counts.values()).reduce((sum, count) => sum + count, 0);
  if (total === 0) {
    return [];
  }

  return Array.from(counts.entries())
    .map(([color, count]) => ({ color, count, percent: Math.round((count / total) * 100) }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 6);
}

export function WardrobeColorPalette({ clothingItems, onSelectColor }: WardrobeColorPaletteProps) {
  const { t } = useTranslation();
  const shares = computeColorShares(clothingItems);

  if (shares.length === 0) {
    return null;
  }

  return (
    <section aria-label={t("ui.yourColours")}>
      <div className={styles.headingRow}>
        <h2>{t("ui.yourColours")}</h2>
        <p className={styles.hint}>{t("ui.colourShare")}</p>
      </div>

      <div
        aria-hidden="true"
        className={styles.bar}
      >
        {shares.map((share) => (
          <span
            className={styles.segment}
            key={share.color}
            style={{ background: swatchForColor(share.color), width: `${share.percent}%` }}
            title={`${share.color} ${share.percent}%`}
          />
        ))}
      </div>

      <div className={styles.legend}>
        {shares.map((share) => (
          <button
            className={styles.legendItem}
            key={share.color}
            onClick={() => onSelectColor?.(share.color)}
            type="button"
          >
            <span
              aria-hidden="true"
              className={styles.dot}
              style={{ background: swatchForColor(share.color) }}
            />
            {share.color} {share.percent}%
          </button>
        ))}
      </div>
    </section>
  );
}
