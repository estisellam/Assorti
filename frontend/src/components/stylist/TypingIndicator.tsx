import { useTranslation } from "react-i18next";

import { AdeleAvatar } from "../common/AdeleAvatar";
import styles from "./TypingIndicator.module.css";

export function TypingIndicator() {
  const { t } = useTranslation();

  return (
    <div className={styles.row}>
      <AdeleAvatar size={36} />
      <span aria-hidden="true" className={styles.bubble}>
        <span className={styles.dot} />
        <span className={styles.dot} />
        <span className={styles.dot} />
      </span>
      <span className={styles.text}>{t("chat.typing")}</span>
    </div>
  );
}
