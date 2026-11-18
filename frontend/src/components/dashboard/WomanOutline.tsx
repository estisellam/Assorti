import styles from "./WomanOutline.module.css";

export function WomanOutline() {
  return (
    <svg
      aria-hidden="true"
      className={styles.outline}
      focusable="false"
      viewBox="0 0 180 320"
    >
      <path
        className={styles.blush}
        d="M109 18c-16 13-24 29-23 49 1 23 18 39 38 53 23 16 36 41 35 72-1 34-18 67-48 98"
      />
      <path
        className={styles.blush}
        d="M99 70c-29 34-48 73-58 117-8 36-5 70 9 102"
      />
      <path
        className={styles.blush}
        d="M72 139c23-8 47-7 72 4"
      />
      <path
        className={styles.olive}
        d="M94 104c-8 24-9 52-3 84 4 22 3 45-3 69"
      />
    </svg>
  );
}
