import { useEffect, useRef } from "react";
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
        <button aria-label="Close modal" className={styles.closeButton} onClick={onClose} type="button">
          <X aria-hidden="true" size={18} />
        </button>
        <div className={styles.iconWrap}>
          <AlertTriangle aria-hidden="true" size={26} />
        </div>
        <h2 id="delete-clothing-title">Delete this piece?</h2>
        <p>
          {item.name} will be permanently removed from your wardrobe. This action
          cannot be undone.
        </p>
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
