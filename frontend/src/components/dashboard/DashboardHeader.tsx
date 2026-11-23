import { getFirstName, formatLongDate, getTimeOfDayGreeting } from "../../utils/format";
import styles from "./DashboardHeader.module.css";

interface DashboardHeaderProps {
  displayName: string;
  itemCount: number;
  outfitCount: number;
}

export function DashboardHeader({ displayName, itemCount, outfitCount }: DashboardHeaderProps) {
  return (
    <header className={styles.header}>
      <div>
        <p className={styles.eyebrow}>{formatLongDate(new Date())}</p>
        <h1>
          {getTimeOfDayGreeting()}, {getFirstName(displayName)}
        </h1>
      </div>
      <p className={styles.counts}>
        {itemCount} {itemCount === 1 ? "piece" : "pieces"} · {outfitCount}{" "}
        {outfitCount === 1 ? "outfit" : "outfits"}
      </p>
    </header>
  );
}
