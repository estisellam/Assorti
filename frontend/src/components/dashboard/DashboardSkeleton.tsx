import { Skeleton } from "../common/Skeleton";
import styles from "./DashboardSkeleton.module.css";
import { useTranslation } from "react-i18next";

export function DashboardSkeleton() {
  const { t } = useTranslation();
  return (
    <div className={styles.page} aria-label={t("ui.loadingDashboard")}>
      <Skeleton className={styles.header} />
      <div className={styles.topGrid}>
        <Skeleton className={styles.look} />
        <div className={styles.sideColumn}>
          <Skeleton className={styles.panel} />
          <Skeleton className={styles.panelSmall} />
          <Skeleton className={styles.panel} />
        </div>
      </div>
      <Skeleton className={styles.palette} />
      <div className={styles.grid}>
        {Array.from({ length: 4 }).map((_, index) => (
          <Skeleton className={styles.item} key={index} />
        ))}
      </div>
    </div>
  );
}
