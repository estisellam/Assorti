import { useTranslation } from "react-i18next";

import styles from "./ClassifyingStatus.module.css";

interface ClassifyingStatusProps {
  compact?: boolean;
  message?: string;
}

export function ClassifyingStatus({ compact = false, message }: ClassifyingStatusProps) {
  const { t } = useTranslation();
  const text = message ?? (compact ? t("wardrobe.classifying") : t("wardrobe.stillClassifying"));
  return (
    <p className={compact ? styles.compact : styles.banner} role="status">
      <span aria-hidden="true" className={styles.dots}>
        <i />
        <i />
        <i />
      </span>
      <span>{text}</span>
    </p>
  );
}
