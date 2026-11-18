import styles from "./ProfileSkeleton.module.css";

export function ProfileSkeleton() {
  return (
    <div className={styles.page} aria-label="Loading profile">
      <section className={styles.hero}>
        <span className={styles.avatar} />
        <span className={styles.lineLarge} />
        <span className={styles.lineSmall} />
      </section>
      <div className={styles.grid}>
        {Array.from({ length: 5 }, (_, index) => (
          <section className={styles.card} key={index}>
            <span className={styles.lineLarge} />
            <span className={styles.lineSmall} />
            <span className={styles.block} />
          </section>
        ))}
      </div>
    </div>
  );
}
