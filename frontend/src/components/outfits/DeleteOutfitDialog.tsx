import { useEffect, useRef } from "react";
import { AlertTriangle, X } from "lucide-react";

import type { Outfit } from "../../types/outfit";
import styles from "./DeleteOutfitDialog.module.css";
import { useTranslation } from "react-i18next";

interface DeleteOutfitDialogProps {
  isDeleting: boolean;
  outfit: Outfit | null;
  onClose: () => void;
  onConfirm: () => Promise<void>;
}

export function DeleteOutfitDialog({
  isDeleting,
  outfit,
  onClose,
  onConfirm,
}: DeleteOutfitDialogProps) {
  const { t } = useTranslation();
  const confirmRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    if (!outfit) {
      return;
    }

    window.setTimeout(() => confirmRef.current?.focus(), 0);
  }, [outfit]);

  useEffect(() => {
    if (!outfit) {
      return undefined;
    }

    function handleKeyDown(event: KeyboardEvent): void {
      if (event.key === "Escape") {
        onClose();
      }
    }

    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [outfit, onClose]);

  if (!outfit) {
    return null;
  }

  return (
    <div className={styles.backdrop} role="presentation">
      <section
        aria-labelledby="delete-outfit-title"
        aria-modal="true"
        className={styles.dialog}
        role="dialog"
      >
        <button
          aria-label={t("ui.closeModal")}
          className={styles.closeButton}
          onClick={onClose}
          type="button"
        >
          <X aria-hidden="true" size={18} />
        </button>
        <div className={styles.iconWrap}>
          <AlertTriangle aria-hidden="true" size={26} />
        </div>
        <h2 id="delete-outfit-title">{t("ui.deleteOutfitTitle")}</h2>
        <p>{outfit.name} will be permanently removed from your styled looks.</p>
        <div className={styles.actions}>
          <button className={styles.secondaryButton} onClick={onClose} type="button">
            Cancel
          </button>
          <button
            className={styles.dangerButton}
            disabled={isDeleting}
            onClick={onConfirm}
            ref={confirmRef}
            type="button"
          >
            {isDeleting ? "Deleting" : "Delete"}
          </button>
        </div>
      </section>
    </div>
  );
}
