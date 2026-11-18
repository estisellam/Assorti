import { Grid2X2, Heart, Layers, Shirt, Sparkles } from "lucide-react";

import type { ProfileStats } from "../../hooks/useProfileData";
import styles from "./ProfileStatistics.module.css";

interface ProfileStatisticsProps {
  stats: ProfileStats;
}

export function ProfileStatistics({ stats }: ProfileStatisticsProps) {
  const statCards = [
    { label: "Clothing Items", value: stats.totalItems, icon: Shirt },
    { label: "Outfits", value: stats.totalOutfits, icon: Sparkles },
    { label: "Favorites", value: stats.favoriteItems, icon: Heart },
    { label: "Recent Adds", value: stats.recentlyAdded, icon: Layers },
    { label: "Top Category", value: stats.mostUsedCategory, icon: Grid2X2 },
  ];

  return (
    <div className={styles.stats}>
      {statCards.map((stat) => {
        const Icon = stat.icon;

        return (
          <article className={styles.stat} key={stat.label}>
            <Icon aria-hidden="true" size={20} />
            <span>{stat.label}</span>
            <strong>{stat.value}</strong>
          </article>
        );
      })}
    </div>
  );
}
