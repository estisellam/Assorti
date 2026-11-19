import { Edit3, Heart, Image, Trash2 } from "lucide-react";

import type { ClothingItem } from "../../types/clothingItem";
import { resolveMediaUrl } from "../../utils/imageUrl";
import styles from "./WardrobeCard.module.css";

interface WardrobeCardProps {
  item: ClothingItem;
  onDelete: () => void;
  onEdit: () => void;
  onReview: () => void;
}

export function WardrobeCard({ item, onDelete, onEdit, onReview }: WardrobeCardProps) {
  const imageUrl = resolveMediaUrl(item.image_path);

  return (
    <article className={styles.card}>
      <div className={styles.imageFrame}>
        {imageUrl ? (
          <img alt={item.name} className={styles.image} src={imageUrl} />
        ) : (
          <div className={styles.imageFallback} aria-hidden="true">
            <Image size={32} />
          </div>
        )}
        {item.is_favorite ? (
          <span className={styles.favoriteBadge}>
            <Heart aria-hidden="true" size={14} />
            Favorite
          </span>
        ) : null}
        {item.analysis_status && item.analysis_status !== "confirmed" && item.analysis_status !== "pending" ? (
          <span className={styles.analysisBadge} data-status={item.analysis_status}>
            {item.analysis_status.replaceAll("_", " ")}
          </span>
        ) : null}
      </div>

      <div className={styles.body}>
        <div className={styles.headingRow}>
          <div>
            <h2 className={styles.name}>{item.name}</h2>
            <p className={styles.brand}>{item.brand || "Unbranded"}</p>
          </div>
          {item.color ? (
            <span className={styles.colorChip} title={`Color: ${item.color}`}>
              {item.color}
            </span>
          ) : null}
        </div>

        <dl className={styles.meta}>
          <div>
            <dt>Category</dt>
            <dd>{item.category_name || "Uncategorized"}</dd>
          </div>
          <div>
            <dt>Season</dt>
            <dd>{item.season || "Any"}</dd>
          </div>
          <div>
            <dt>Occasion</dt>
            <dd>{item.occasion || "Open"}</dd>
          </div>
        </dl>

        <div className={styles.actions}>
          {item.review_needed || item.analysis_status === "pending_review" || item.analysis_status === "scene_review" || item.analysis_status === "failed" ? (
            <button className={styles.reviewButton} onClick={onReview} type="button">Review analysis</button>
          ) : null}
          <button className={styles.editButton} onClick={onEdit} type="button">
            <Edit3 aria-hidden="true" size={16} />
            Edit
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
