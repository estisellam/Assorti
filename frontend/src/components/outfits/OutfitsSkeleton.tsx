import styles from "./OutfitsSkeleton.module.css";

const skeletonCards = Array.from({ length: 6 }, (_, index) => index);

export function OutfitsSkeleton() {
  return (
    <section className={styles.grid} aria-label="Loading outfits">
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
