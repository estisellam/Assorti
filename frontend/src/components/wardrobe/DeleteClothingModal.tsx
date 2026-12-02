import { useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import { AlertTriangle, X } from "lucide-react";

import type { ClothingItem } from "../../types/clothingItem";
import styles from "./DeleteClothingModal.module.css";

interface DeleteClothingModalProps {
  isDeleting: boolean;
  item: ClothingItem | null;
  onClose: () => void;
  onConfirm: () => Promise<void>;
}

export function DeleteClothingModal({
  isDeleting,
  item,
  onClose,
  onConfirm,
}: DeleteClothingModalProps) {
  const { t } = useTranslation();
  const confirmRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    if (!item) {
      return;
    }

    window.setTimeout(() => confirmRef.current?.focus(), 0);
  }, [item]);

  useEffect(() => {
    if (!item) {
      return undefined;
    }

    function handleKeyDown(event: KeyboardEvent): void {
      if (event.key === "Escape") {
        onClose();
      }
    }

    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [item, onClose]);

  if (!item) {
    return null;
  }

  return (
    <div className={styles.backdrop} role="presentation">
      <section
        aria-labelledby="delete-clothing-title"
        aria-modal="true"
        className={styles.dialog}
        role="dialog"
      >
        <button aria-label={t("common.closeModal")} className={styles.closeButton} onClick={onClose} type="button">
          <X aria-hidden="true" size={18} />
        </button>
        <div className={styles.iconWrap}>
          <AlertTriangle aria-hidden="true" size={26} />
        </div>
        <h2 id="delete-clothing-title">{t("wardrobe.deleteTitle")}</h2>
        <p>{t("wardrobe.deleteBody", { name: item.name })}</p>
        <div className={styles.actions}>
          <button className={styles.secondaryButton} onClick={onClose} type="button">
            {t("common.cancel")}
          </button>
          <button
            className={styles.dangerButton}
            disabled={isDeleting}
            onClick={onConfirm}
            ref={confirmRef}
            type="button"
          >
            {isDeleting ? t("common.deleting") : t("common.delete")}
          </button>
        </div>
      </section>
    </div>
  );
}
