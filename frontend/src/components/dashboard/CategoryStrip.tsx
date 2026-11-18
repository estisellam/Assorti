import { Shirt } from "lucide-react";
import { KeyboardEvent } from "react";
import { useNavigate } from "react-router-dom";

import { Card } from "../common/Card";
import { SectionHeader } from "./SectionHeader";
import { routes } from "../../routes/paths";
import type { CategorySummary } from "../../types/dashboard";
import { resolveMediaUrl } from "../../utils/imageUrl";
import styles from "./CategoryStrip.module.css";

interface CategoryStripProps {
  categories: CategorySummary[];
}

export function CategoryStrip({ categories }: CategoryStripProps) {
  const navigate = useNavigate();
  const visibleCategories = categories.slice(0, 6);
  const openWardrobe = () => navigate(routes.wardrobe);

  function handleCardKeyDown(event: KeyboardEvent<HTMLDivElement>): void {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      openWardrobe();
    }
  }

  return (
    <section aria-labelledby="categories-heading">
      <SectionHeader actionLabel="View all" onAction={openWardrobe} title="Categories" />
      {visibleCategories.length > 0 ? (
        <div className={styles.grid}>
          {visibleCategories.map(({ category, itemCount, imagePath }) => {
            const imageUrl = resolveMediaUrl(imagePath);
            return (
              <Card
                aria-label={`Open wardrobe category ${category.name}`}
                className={styles.card}
                key={category.id}
                onClick={openWardrobe}
                onKeyDown={handleCardKeyDown}
                role="button"
                tabIndex={0}
              >
                <div className={styles.media}>
                  {imageUrl ? (
                    <img alt="" src={imageUrl} />
                  ) : (
                    <Shirt aria-hidden="true" className={styles.icon} size={44} />
                  )}
                </div>
                <div className={styles.body}>
                  <p className={styles.name}>{category.name}</p>
                  <p className={styles.count}>
                    {itemCount} {itemCount === 1 ? "item" : "items"}
                  </p>
                </div>
              </Card>
            );
          })}
        </div>
      ) : (
        <p className={styles.empty}>No categories yet.</p>
      )}
    </section>
  );
}
