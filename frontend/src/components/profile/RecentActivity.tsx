import { Shirt, Sparkles } from "lucide-react";

import type { RecentActivityItem } from "../../hooks/useProfileData";
import { formatShortDate } from "../../utils/format";
import styles from "./RecentActivity.module.css";

interface RecentActivityProps {
  items: RecentActivityItem[];
}

export function RecentActivity({ items }: RecentActivityProps) {
  if (items.length === 0) {
    return (
      <div className={styles.empty}>
        <span />
        <p>No recent wardrobe activity yet.</p>
      </div>
    );
  }

  return (
    <ul className={styles.list}>
      {items.map((item) => {
        const Icon = item.type === "outfit" ? Sparkles : Shirt;

        return (
          <li className={styles.item} key={`${item.type}-${item.id}`}>
            <span className={styles.icon}>
              <Icon aria-hidden="true" size={18} />
            </span>
            <span className={styles.copy}>
              <strong>{item.label}</strong>
              <span>{item.meta}</span>
            </span>
            <time dateTime={item.timestamp}>{formatShortDate(item.timestamp)}</time>
          </li>
        );
      })}
    </ul>
  );
}
