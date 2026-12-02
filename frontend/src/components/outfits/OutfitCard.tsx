import { Copy, Edit3, Heart, Images, Trash2 } from "lucide-react";
import { useTranslation } from "react-i18next";

import i18n from "../../i18n";
import { translateLabel } from "../../i18n/labels";
import type { Outfit } from "../../types/outfit";
import { formatMonthDay, formatOccasionLabel } from "../../utils/format";
import { resolveMediaUrl } from "../../utils/imageUrl";
import { CroppedGarmentImage } from "../common/CroppedGarmentImage";
import styles from "./OutfitCard.module.css";

interface OutfitCardProps {
  outfit: Outfit;
  onDelete: () => void;
  onDuplicate: () => void;
  onEdit: () => void;
}

export function outfitSummaryLine(outfit: Outfit): string {
  const count = outfit.clothing_items.length;
  const pieces = i18n.t(count === 1 ? "counts.piece" : "counts.pieces", { count });
  const occasion = formatOccasionLabel(outfit.occasion);
  return [occasion ? translateLabel(occasion) : null, pieces, formatMonthDay(outfit.created_at)]
    .filter(Boolean)
    .join(" · ");
}

export function OutfitCard({
  outfit,
  onDelete,
  onDuplicate,
  onEdit,
}: OutfitCardProps) {
  const { t } = useTranslation();
  const pieces = outfit.clothing_items.filter((item) => item.image_path || item.name);
  const coverUrl = resolveMediaUrl(outfit.image_path);

  return (
    <article className={styles.card}>
      <div className={styles.collage}>
        {pieces.length > 0 ? (
          pieces.map((item) => {
            const imageUrl = resolveMediaUrl(item.image_path);
            return (
              <div className={styles.cell} key={item.id}>
                {imageUrl ? (
                  <CroppedGarmentImage
                    alt={item.name}
                    className={`${styles.cellImage} garmentPhoto`}
                    crop={item.image_crop}
                    src={imageUrl}
                  />
                ) : (
                  <span className={styles.cellFallback} aria-hidden="true" />
                )}
              </div>
            );
          })
        ) : coverUrl ? (
          <img alt={outfit.name} className={`${styles.cellImage} garmentPhoto`} src={coverUrl} />
        ) : (
          <div className={styles.fallback} aria-hidden="true">
            <Images size={34} />
          </div>
        )}

        {outfit.is_favorite ? (
          <span className={styles.favorite}>
            <Heart aria-hidden="true" size={14} />
            {t("common.favorite")}
          </span>
        ) : null}
      </div>

      <div className={styles.body}>
        <h2>{outfit.name}</h2>
        <p className={styles.summary}>{outfitSummaryLine(outfit)}</p>

        <div className={styles.actions}>
          <button className={styles.actionButton} onClick={onEdit} type="button">
            <Edit3 aria-hidden="true" size={16} />
            Edit
          </button>
          <button className={styles.actionButton} onClick={onDuplicate} type="button">
            <Copy aria-hidden="true" size={16} />
            Duplicate
          </button>
          <button className={styles.deleteButton} onClick={onDelete} type="button">
            <Trash2 aria-hidden="true" size={16} />
            Delete
          </button>
        </div>
      </div>
    </article>
  );
}
