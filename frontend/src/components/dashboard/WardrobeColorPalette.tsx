import type { ClothingItem } from "../../types/clothingItem";
import { swatchForColor } from "./colorSwatches";
import styles from "./WardrobeColorPalette.module.css";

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
  const shares = computeColorShares(clothingItems);

  if (shares.length === 0) {
    return null;
  }

  return (
    <section className={styles.card} aria-label="Your wardrobe in colour">
      <div className={styles.headingRow}>
        <div>
          <span className={styles.eyebrow}>la palette</span>
          <h2>Your wardrobe in colour</h2>
        </div>
        <p className={styles.hint}>Tap a colour to see those pieces</p>
      </div>

      <div className={styles.swatchRow}>
        {shares.map((share) => (
          <button
            className={styles.swatch}
            key={share.color}
            onClick={() => onSelectColor?.(share.color)}
            style={{ background: swatchForColor(share.color) }}
            type="button"
          >
            <span className="srOnly">{share.color}</span>
          </button>
        ))}
      </div>

      <div className={styles.labelRow}>
        {shares.map((share) => (
          <span className={styles.label} key={share.color}>
            {share.color} {share.percent}%
          </span>
        ))}
      </div>
    </section>
  );
}
