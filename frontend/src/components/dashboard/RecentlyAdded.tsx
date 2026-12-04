import { ArrowRight } from "lucide-react";
import { useNavigate } from "react-router-dom";

import type { ClothingItem } from "../../types/clothingItem";
import { resolveMediaUrl } from "../../utils/imageUrl";
import { GarmentFrame } from "../common/GarmentFrame";
import { routes } from "../../routes/paths";
import styles from "./RecentlyAdded.module.css";
import { useTranslation } from "react-i18next";

interface RecentlyAddedProps {
  items: ClothingItem[];
}

export function RecentlyAdded({ items }: RecentlyAddedProps) {
  const { t } = useTranslation();
  const navigate = useNavigate();

  if (items.length === 0) {
    return null;
  }

  const recent = [...items]
    .sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime())
    .slice(0, 4);

  return (
    <section aria-label={t("ui.recentlyAdded")}>
      <div className={styles.headingRow}>
        <h2>{t("ui.recentlyAdded")}</h2>
        <button onClick={() => navigate(routes.wardrobe)} type="button">
          View wardrobe
          <ArrowRight aria-hidden="true" size={16} />
        </button>
      </div>

      <div className={styles.grid}>
        {recent.map((item) => (
          <button
            className={styles.item}
            key={item.id}
            onClick={() => navigate(`${routes.wardrobe}/${item.id}/edit`)}
            type="button"
          >
            <GarmentFrame
              crop={item.image_crop}
              imageUrl={resolveMediaUrl(item.image_path)}
              name={item.name}
            />
            <span className={styles.name}>{item.name}</span>
            <span className={styles.meta}>
              {[item.category_name, item.color].filter(Boolean).join(" · ")}
            </span>
          </button>
        ))}
      </div>
    </section>
  );
}
