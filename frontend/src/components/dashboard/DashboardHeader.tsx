import { useTranslation } from "react-i18next";

import { getFirstName, formatLongDate, getTimeOfDayGreeting } from "../../utils/format";
import styles from "./DashboardHeader.module.css";

interface DashboardHeaderProps {
  displayName: string;
  itemCount: number;
  outfitCount: number;
}

export function DashboardHeader({ displayName, itemCount, outfitCount }: DashboardHeaderProps) {
  const { t } = useTranslation();

  return (
    <header className={styles.header}>
      <div>
        <p className={styles.eyebrow}>{formatLongDate(new Date())}</p>
        <h1>
          {getTimeOfDayGreeting()}, {getFirstName(displayName) || t("greeting.there")}
        </h1>
      </div>
      <p className={styles.counts}>
        {t(itemCount === 1 ? "counts.piece" : "counts.pieces", { count: itemCount })} ·{" "}
        {t(outfitCount === 1 ? "counts.outfit" : "counts.outfits", { count: outfitCount })}
      </p>
    </header>
  );
}
