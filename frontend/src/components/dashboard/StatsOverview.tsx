import { Plus } from "lucide-react";
import { useNavigate } from "react-router-dom";

import { Button } from "../common/Button";
import { SectionHeader } from "./SectionHeader";
import { routes } from "../../routes/paths";
import type { DashboardStats } from "../../types/dashboard";
import styles from "./StatsOverview.module.css";

interface StatsOverviewProps {
  stats: DashboardStats;
}

export function StatsOverview({ stats }: StatsOverviewProps) {
  const navigate = useNavigate();
  const items = [
    { label: "Items", value: stats.clothingItems },
    { label: "Outfits", value: stats.outfits },
    { label: "Favorites", value: stats.favoriteItems },
    { label: "Categories", value: stats.categories },
  ];

  return (
    <section aria-labelledby="wardrobe-overview">
      <SectionHeader title="Wardrobe overview" />
      <div className={styles.wrap}>
        <div className={styles.stats}>
          {items.map((item) => (
            <div className={styles.stat} key={item.label}>
              <span className={styles.number}>{item.value}</span>
              <span className={styles.label}>{item.label}</span>
            </div>
          ))}
        </div>
        <Button onClick={() => navigate(`${routes.wardrobe}/new`)}>
          <Plus aria-hidden="true" size={18} />
          Add item
        </Button>
      </div>
    </section>
  );
}
