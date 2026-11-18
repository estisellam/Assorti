import { Skeleton } from "../common/Skeleton";
import styles from "./DashboardSkeleton.module.css";

export function DashboardSkeleton() {
  return (
    <div className={styles.layout} aria-label="Loading dashboard">
      <div className={styles.main}>
        <Skeleton className={styles.header} />
        <Skeleton className={styles.search} />
        <Skeleton className={styles.stats} />
        <div className={styles.strip}>
          {Array.from({ length: 6 }).map((_, index) => (
            <Skeleton className={styles.category} key={index} />
          ))}
        </div>
        <div className={styles.outfits}>
          {Array.from({ length: 4 }).map((_, index) => (
            <Skeleton className={styles.outfit} key={index} />
          ))}
        </div>
      </div>
      <div className={styles.rail}>
        <Skeleton className={styles.quote} />
        <Skeleton className={styles.panel} />
        <Skeleton className={styles.panel} />
      </div>
    </div>
  );
}
