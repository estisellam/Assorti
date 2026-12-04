import { useState } from "react";

import { useAuth } from "../../contexts/AuthContext";
import styles from "./DeleteAccountCard.module.css";
import { useTranslation } from "react-i18next";

export function DeleteAccountCard() {
  const { t } = useTranslation();
  const { deleteAccount, user } = useAuth();
  const [isConfirming, setIsConfirming] = useState(false);
  const [confirmationText, setConfirmationText] = useState("");
  const [error, setError] = useState("");
  const [isDeleting, setIsDeleting] = useState(false);

  const expectedConfirmation = user?.email ?? "";
  const canDelete = confirmationText.trim() === expectedConfirmation && !isDeleting;

  function startConfirming(): void {
    setIsConfirming(true);
    setConfirmationText("");
    setError("");
  }

  function cancelConfirming(): void {
    setIsConfirming(false);
    setConfirmationText("");
    setError("");
  }

  async function handleDelete(): Promise<void> {
    if (!canDelete) {
      return;
    }

    setError("");
    setIsDeleting(true);
    try {
      await deleteAccount();
    } catch (deleteError) {
      setError(deleteError instanceof Error ? deleteError.message : t("ui.deleteFailed"));
      setIsDeleting(false);
    }
  }

  if (!isConfirming) {
    return (
      <div className={styles.card}>
        <p className={styles.description}>
          Permanently delete your account, wardrobe, outfits, and conversations. This cannot be
          undone.
        </p>
        <button className={styles.deleteButton} onClick={startConfirming} type="button">
          Delete Account
        </button>
      </div>
    );
  }

  return (
    <div className={styles.card}>
      <p className={styles.description}>
        Type your email address (<strong>{expectedConfirmation}</strong>) to confirm permanent
        deletion.
      </p>
      <input
        aria-label={t("ui.confirmDeletion")}
        className={styles.confirmInput}
        onChange={(event) => setConfirmationText(event.target.value)}
        value={confirmationText}
      />

      {error ? <p className={styles.error}>{error}</p> : null}

      <div className={styles.actions}>
        <button
          className={styles.cancelButton}
          disabled={isDeleting}
          onClick={cancelConfirming}
          type="button"
        >
          Cancel
        </button>
        <button
          className={styles.deleteButton}
          disabled={!canDelete}
          onClick={() => {
            void handleDelete();
          }}
          type="button"
        >
          {isDeleting ? t("ui.deleting") : t("ui.permanentlyDelete")}
        </button>
      </div>
    </div>
  );
}
