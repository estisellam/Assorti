import { useTranslation } from "react-i18next";

import styles from "./WardrobeSkeleton.module.css";

const skeletonCards = Array.from({ length: 8 }, (_, index) => index);

export function WardrobeSkeleton() {
  const { t } = useTranslation();

  return (
    <section className={styles.grid} aria-label={t("wardrobe.loading")}>
      {skeletonCards.map((card) => (
        <article className={styles.card} key={card}>
          <div className={styles.image} />
          <div className={styles.body}>
            <span className={styles.lineLarge} />
            <span className={styles.lineSmall} />
            <div className={styles.meta}>
              <span />
              <span />
              <span />
            </div>
          </div>
        </article>
      ))}
    </section>
  );
}
