import { Edit3, Heart, Image, MoreHorizontal, Trash2 } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";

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
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  const menuId = useId();

  useEffect(() => {
    if (!isMenuOpen) {
      return;
    }

    function handlePointerDown(event: MouseEvent): void {
      if (!menuRef.current?.contains(event.target as Node)) {
        setIsMenuOpen(false);
      }
    }

    function handleKeyDown(event: KeyboardEvent): void {
      if (event.key === "Escape") {
        setIsMenuOpen(false);
      }
    }

    document.addEventListener("mousedown", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [isMenuOpen]);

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
            <span
              aria-label={`Color: ${item.color}`}
              className={styles.colorChip}
              title={`Color: ${item.color}`}
            >
              {item.color}
            </span>
          ) : null}
          <div className={styles.menuWrap} ref={menuRef}>
            <button
              aria-controls={isMenuOpen ? menuId : undefined}
              aria-expanded={isMenuOpen}
              aria-haspopup="true"
              aria-label={`More actions for ${item.name}`}
              className={[styles.menuTrigger, isMenuOpen ? styles.menuTriggerOpen : ""]
                .filter(Boolean)
                .join(" ")}
              onClick={() => setIsMenuOpen((open) => !open)}
              type="button"
            >
              <MoreHorizontal aria-hidden="true" size={18} />
            </button>
            {isMenuOpen ? (
              <div className={styles.menu} id={menuId} role="menu">
                <button
                  className={styles.menuItem}
                  onClick={() => {
                    setIsMenuOpen(false);
                    onEdit();
                  }}
                  role="menuitem"
                  type="button"
                >
                  <Edit3 aria-hidden="true" size={15} />
                  Edit
                </button>
                <button
                  className={[styles.menuItem, styles.menuItemDanger].join(" ")}
                  onClick={() => {
                    setIsMenuOpen(false);
                    onDelete();
                  }}
                  role="menuitem"
                  type="button"
                >
                  <Trash2 aria-hidden="true" size={15} />
                  Delete
                </button>
              </div>
            ) : null}
          </div>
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

        {item.review_needed || item.analysis_status === "pending_review" || item.analysis_status === "scene_review" || item.analysis_status === "failed" ? (
          <div className={styles.actions}>
            <button className={styles.reviewButton} onClick={onReview} type="button">Review analysis</button>
          </div>
        ) : null}
      </div>
    </article>
  );
}
