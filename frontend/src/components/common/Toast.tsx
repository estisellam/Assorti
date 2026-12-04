import { CheckCircle2, X, XCircle } from "lucide-react";

import styles from "./Toast.module.css";
import { useTranslation } from "react-i18next";

export type ToastVariant = "success" | "error";

interface ToastProps {
  message: string;
  variant: ToastVariant;
  onDismiss: () => void;
}

export function Toast({ message, variant, onDismiss }: ToastProps) {
  const { t } = useTranslation();
  const classes = [styles.toast, styles[variant]].join(" ");

  return (
    <div aria-live="polite" className={classes} role="status">
      {variant === "success" ? (
        <CheckCircle2 aria-hidden="true" size={18} />
      ) : (
        <XCircle aria-hidden="true" size={18} />
      )}
      <span>{message}</span>
      <button aria-label={t("ui.dismissNotification")} className={styles.dismiss} onClick={onDismiss} type="button">
        <X aria-hidden="true" size={14} />
      </button>
    </div>
  );
}
