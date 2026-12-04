import { X } from "lucide-react";

import type { ClothingItem } from "../../types/clothingItem";
import { resolveMediaUrl } from "../../utils/imageUrl";
import { CroppedGarmentImage } from "../common/CroppedGarmentImage";
import { getPreviewSlot, previewSlots } from "./outfitOptions";
import styles from "./OutfitPreview.module.css";
import { useTranslation } from "react-i18next";

interface OutfitPreviewProps {
  selectedItems: ClothingItem[];
  onRemove: (itemId: string) => void;
}

export function OutfitPreview({ selectedItems, onRemove }: OutfitPreviewProps) {
  const { t } = useTranslation();
  return (
    <section className={styles.preview} aria-label={t("ui.outfitPreview")}>
      <div className={styles.header}>
        <span>{t("ui.livePreview")}</span>
        <strong>{selectedItems.length} pieces</strong>
      </div>

      <div className={styles.slots}>
        {previewSlots.map((slot) => {
          const slotItems = selectedItems.filter((item) => getPreviewSlot(item) === slot);

          return (
            <div className={styles.slot} key={slot}>
              <span className={styles.slotLabel}>{slot}</span>
              {slotItems.length > 0 ? (
                <div className={styles.slotItems}>
                  {slotItems.map((item) => {
                    const imageUrl = resolveMediaUrl(item.image_path);

                    return (
                      <article className={styles.previewItem} key={item.id}>
                        {imageUrl ? (
                          <span className={styles.previewFrame}>
                            <CroppedGarmentImage
                              alt=""
                              className={`${styles.previewImage} garmentPhoto`}
                              crop={item.image_crop}
                              src={imageUrl}
                            />
                          </span>
                        ) : (
                          <span className={styles.previewFallback} aria-hidden="true" />
                        )}
                        <span className={styles.previewName}>{item.name}</span>
                        <button
                          aria-label={`Remove ${item.name}`}
                          className={styles.removeButton}
                          onClick={() => onRemove(item.id)}
                          type="button"
                        >
                          <X aria-hidden="true" size={14} />
                        </button>
                      </article>
                    );
                  })}
                </div>
              ) : (
                <div className={styles.placeholder}>{t("ui.awaitingPiece")}</div>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}
