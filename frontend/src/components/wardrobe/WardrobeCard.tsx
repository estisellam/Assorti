import { Edit3, Heart, Image, MoreHorizontal, Trash2 } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { translateCategoryLabel } from "../../i18n/labels";
import type { ClothingItem } from "../../types/clothingItem";
import { resolveMediaUrl } from "../../utils/imageUrl";
import { CroppedGarmentImage } from "../common/CroppedGarmentImage";
import { analysisStillRunning } from "../../services/backgroundAnalysis";
import { ClassifyingStatus } from "./ClassifyingStatus";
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
  const { t } = useTranslation();
  const imageUrl = resolveMediaUrl(item.image_path);
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  const menuId = useId();
  const reviewNeeded = needsReview(item);
  const classifying = analysisStillRunning(item.analysis_status);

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

        {classifying ? (
          <div className={styles.classifyingBadge}>
            <ClassifyingStatus compact />
          </div>
        ) : null}

        {reviewNeeded && !classifying ? (
          <button className={styles.reviewBadge} onClick={onReview} type="button">
            {t("wardrobe.toReview")}
          </button>
        ) : null}

        <button
          aria-label={item.is_favorite ? t("wardrobe.removeFavorite", { name: item.name }) : t("wardrobe.addFavorite", { name: item.name })}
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
          <p className={styles.category}>
            {classifying ? t("wardrobe.classifying") : translateCategoryLabel(item.category_name || t("wardrobe.uncategorized"))}
          </p>
        </div>

        <div className={styles.menuWrap} ref={menuRef}>
          <button
            aria-controls={isMenuOpen ? menuId : undefined}
            aria-expanded={isMenuOpen}
            aria-haspopup="true"
            aria-label={t("wardrobe.moreActions", { name: item.name })}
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
                {t("common.edit")}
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
                {t("common.delete")}
              </button>
            </div>
          ) : null}
        </div>
      </div>
    </article>
  );
}
