import { AdeleAvatar } from "../common/AdeleAvatar";
import styles from "./TypingIndicator.module.css";

export function TypingIndicator() {
  return (
    <div className={styles.row} aria-label="Adèle is typing">
      <AdeleAvatar size={36} />
      <span className={styles.text}>Adèle is typing…</span>
    </div>
  );
}
