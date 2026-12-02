import { Copy, Edit3, Heart, Images, Trash2 } from "lucide-react";

import type { Outfit } from "../../types/outfit";
import { formatShortDate } from "../../utils/format";
import { resolveMediaUrl } from "../../utils/imageUrl";
import styles from "./OutfitCard.module.css";

interface OutfitCardProps {
  outfit: Outfit;
  onDelete: () => void;
  onDuplicate: () => void;
  onEdit: () => void;
}

export function OutfitCard({
  outfit,
  onDelete,
  onDuplicate,
  onEdit,
}: OutfitCardProps) {
  const coverUrl =
    resolveMediaUrl(outfit.image_path) ??
    resolveMediaUrl(outfit.clothing_items.find((item) => item.image_path)?.image_path ?? null);

  return (
    <article className={styles.card}>
      <div className={styles.cover}>
        {coverUrl ? (
          <img alt={outfit.name} className={`${styles.image} garmentPhoto`} src={coverUrl} />
        ) : (
          <div className={styles.fallback} aria-hidden="true">
            <Images size={34} />
          </div>
        )}

        {outfit.is_favorite ? (
          <span className={styles.favorite}>
            <Heart aria-hidden="true" size={14} />
            Favorite
          </span>
        ) : null}
      </div>

      <div className={styles.body}>
        <div className={styles.heading}>
          <h2>{outfit.name}</h2>
          <span>{formatShortDate(outfit.created_at)}</span>
        </div>

        <dl className={styles.meta}>
          <div>
            <dt>Occasion</dt>
            <dd>{outfit.occasion || "Open"}</dd>
          </div>
          <div>
            <dt>Season</dt>
            <dd>{outfit.season || "Any"}</dd>
          </div>
          <div>
            <dt>Pieces</dt>
            <dd>{outfit.clothing_items.length}</dd>
          </div>
        </dl>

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
