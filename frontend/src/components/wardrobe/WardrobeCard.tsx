import { Edit3, Heart, Image, MoreHorizontal, Trash2 } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";

import type { ClothingItem } from "../../types/clothingItem";
import { resolveMediaUrl } from "../../utils/imageUrl";
import { CroppedGarmentImage } from "../common/CroppedGarmentImage";
import styles from "./WardrobeCard.module.css";

interface WardrobeCardProps {
  item: ClothingItem;
  onDelete: () => void;
  onEdit: () => void;
  onReview: () => void;
  onToggleFavorite: () => void;
}

function needsReview(item: ClothingItem): boolean {
  return Boolean(
    item.review_needed ||
      item.analysis_status === "pending_review" ||
      item.analysis_status === "scene_review" ||
      item.analysis_status === "failed",
  );
}

export function WardrobeCard({ item, onDelete, onEdit, onReview, onToggleFavorite }: WardrobeCardProps) {
  const imageUrl = resolveMediaUrl(item.image_path);
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  const menuId = useId();
  const reviewNeeded = needsReview(item);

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
          <CroppedGarmentImage
            alt={item.name}
            className={`${styles.image} garmentPhoto`}
            crop={item.image_crop}
            src={imageUrl}
          />
        ) : (
          <div className={styles.imageFallback} aria-hidden="true">
            <Image size={28} />
          </div>
        )}

        {reviewNeeded ? (
          <button className={styles.reviewBadge} onClick={onReview} type="button">
            To review
          </button>
        ) : null}

        <button
          aria-label={item.is_favorite ? `Remove ${item.name} from favorites` : `Add ${item.name} to favorites`}
          aria-pressed={item.is_favorite}
          className={styles.favoriteButton}
          onClick={onToggleFavorite}
          type="button"
        >
          <Heart aria-hidden="true" fill={item.is_favorite ? "currentColor" : "none"} size={16} />
        </button>
      </div>

      <div className={styles.body}>
        <div>
          <h2 className={styles.name}>{item.name}</h2>
          <p className={styles.category}>{item.category_name || "Uncategorized"}</p>
        </div>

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
            <MoreHorizontal aria-hidden="true" size={16} />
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
    </article>
  );
}
