import type { Category } from "../../types/category";
import styles from "./CategoryTabs.module.css";

interface CategoryTabsProps {
  categories: Category[];
  counts: Map<string, number>;
  totalCount: number;
  selectedCategoryId: string;
  onSelect: (categoryId: string) => void;
}

export function CategoryTabs({
  categories,
  counts,
  totalCount,
  selectedCategoryId,
  onSelect,
}: CategoryTabsProps) {
  return (
    <div className={styles.tabs} role="tablist" aria-label="Filter by category">
      <button
        aria-selected={selectedCategoryId === ""}
        className={[styles.tab, selectedCategoryId === "" ? styles.tabActive : ""].join(" ")}
        onClick={() => onSelect("")}
        role="tab"
        type="button"
      >
        All {totalCount}
      </button>
      {categories.map((category) => {
        const count = counts.get(category.id) ?? 0;
        if (count === 0) {
          return null;
        }
        return (
          <button
            aria-selected={selectedCategoryId === category.id}
            className={[styles.tab, selectedCategoryId === category.id ? styles.tabActive : ""].join(" ")}
            key={category.id}
            onClick={() => onSelect(category.id)}
            role="tab"
            type="button"
          >
            {category.name} {count}
          </button>
        );
      })}
    </div>
  );
}
