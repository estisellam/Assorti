import styles from "./TypingIndicator.module.css";

export function TypingIndicator() {
  return (
    <div className={styles.typing} aria-label="Stylist is typing">
      <span />
      <span />
      <span />
    </div>
  );
}
