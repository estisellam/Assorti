import styles from "./WomanOutline.module.css";

/**
 * Elegant croquis-style line figure for the dashboard's quote card. Natural,
 * realistic proportions (not an elongated runway croquis) — a clean, single-tone
 * contour plus a subtle centerline, left open so outfits/garments can be layered
 * on top of it later. Original artwork, decorative only (aria-hidden).
 */
export function WomanOutline() {
  return (
    <svg
      aria-hidden="true"
      className={styles.outline}
      focusable="false"
      viewBox="0 0 200 380"
    >
      <ellipse className={styles.blush} cx="100" cy="34" rx="18" ry="22" />
      <path
        className={styles.blush}
        d="M92,55 C92,64 93,72 98,78"
      />
      <path
        className={styles.blush}
        d="M108,55 C108,64 107,72 102,78"
      />
      <path
        className={styles.blush}
        d="M100,78
           C118,78 128,70 130,78
           C136,96 138,120 134,148
           C132,164 136,172 134,186
           C140,210 142,235 140,255
           C141,278 143,305 142,330
           C142,340 138,348 130,352
           L116,350
           C118,330 118,300 114,275
           C112,262 110,250 108,236
           C106,222 102,210 100,202
           C98,210 94,222 92,236
           C90,250 88,262 86,275
           C82,300 82,330 84,350
           L70,352
           C62,348 58,340 58,330
           C57,305 59,278 60,255
           C58,235 60,210 66,186
           C64,172 68,164 66,148
           C62,120 64,96 70,78
           C72,70 82,78 100,78
           Z"
      />
      <path
        className={styles.blushLight}
        d="M70,82 C58,100 50,115 52,130 C54,150 56,165 58,175 C59,182 61,187 64,190"
      />
      <path
        className={styles.blushLight}
        d="M130,82 C142,95 150,105 148,118 C146,132 142,142 140,150 C136,158 128,160 122,160"
      />
      <path className={styles.olive} d="M100,80 L100,200" />
    </svg>
  );
}
